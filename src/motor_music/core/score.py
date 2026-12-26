"""The note editor's score: three monophonic lanes, the limits the printer sets, and MIDI in and out.

Lanes: melody plays on motor A, middle on motor B and bass on the Z motor. Times are in ticks at
TICKS_PER_BEAT, so the page and Python agree exactly on where a note starts and ends.
"""
from __future__ import annotations

import re
import struct
from dataclasses import dataclass

from . import melody, midi, motion
from .errors import SafetyError
from .limits import MachineProfile
from .melody import Chord

TICKS_PER_BEAT = 480
MELODY, MIDDLE, BASS = 0, 1, 2
LANE_NAMES = ("melody", "middle", "bass")
LANE_COUNT = len(LANE_NAMES)
MIN_BPM, MAX_BPM = 40, 240
DEFAULT_BPM = 120
MAX_NOTES = 4000
LOWEST_PITCH, HIGHEST_PITCH = 0, 127
SECONDS_PER_MINUTE = 60.0
MAX_NAME_CHARACTERS = 40
NAME_PATTERN = re.compile(r"[A-Za-z0-9 _-]+")
BLOCKED_NAME_WORDS = ("conf", "cert", "secret")  # the plugin audit hook refuses paths containing these
SCORE_MARKER = b"Motor Music score v1"  # tells an import that the channels are lanes
MICROSECONDS_PER_MINUTE = 60_000_000
NOTE_ON, NOTE_OFF, META = 0x90, 0x80, 0xFF
META_TEXT, META_TEMPO, META_END = 0x01, 0x51, 0x2F
MIDI_HEADER_LENGTH = 6
TEMPO_BYTES = 3
EXPORT_VELOCITY = 80
OCTAVE = 12


@dataclass(frozen=True, order=True)
class ScoreNote:
    lane: int
    pitch: int
    start: int
    length: int

    @property
    def end(self) -> int:
        return self.start + self.length


@dataclass(frozen=True)
class Score:
    bpm: int
    notes: tuple

    def seconds(self, ticks: int) -> float:
        return ticks * SECONDS_PER_MINUTE / (self.bpm * TICKS_PER_BEAT)

    def ticks(self, seconds: float) -> int:
        return round(seconds * self.bpm * TICKS_PER_BEAT / SECONDS_PER_MINUTE)


@dataclass(frozen=True)
class Problem:
    index: int | None
    reason: str


@dataclass(frozen=True)
class CheckResult:
    problems: list
    seconds: float


@dataclass(frozen=True)
class Imported:
    score: Score
    transpose: int
    folded: int


# --- Page data ---


def _integer(value, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or int(value) != value:
        raise ValueError(f"{name} must be a whole number")
    return int(value)


def _note_from_dict(item) -> ScoreNote:
    if not isinstance(item, dict):
        raise ValueError("each note must be an object")
    note = ScoreNote(*(_integer(item.get(key), key) for key in ("lane", "pitch", "start", "length")))
    if not 0 <= note.lane < LANE_COUNT:
        raise ValueError("lane must be 0, 1 or 2")
    if not LOWEST_PITCH <= note.pitch <= HIGHEST_PITCH:
        raise ValueError("pitch must be a MIDI note number")
    if note.start < 0 or note.length <= 0:
        raise ValueError("notes need a start of 0 or more and a positive length")
    return note


def from_dict(data) -> Score:
    """Validates a score sent by the page. Structural errors raise ValueError; playability is check()'s job."""
    if not isinstance(data, dict) or not isinstance(data.get("notes"), list):
        raise ValueError("a score needs a list of notes")
    bpm = _integer(data.get("bpm"), "bpm")
    if not MIN_BPM <= bpm <= MAX_BPM:
        raise ValueError(f"BPM must be {MIN_BPM} to {MAX_BPM}")
    if len(data["notes"]) > MAX_NOTES:
        raise ValueError(f"a score can hold at most {MAX_NOTES} notes")
    return Score(bpm, tuple(sorted(_note_from_dict(item) for item in data["notes"])))


def to_dict(score: Score) -> dict:
    return {
        "bpm": score.bpm,
        "notes": [{"lane": n.lane, "pitch": n.pitch, "start": n.start, "length": n.length} for n in score.notes],
    }


# --- Limits ---


def _lone_chord(lane: int, pitch: int, seconds: float) -> Chord:
    """How a note sounds with no other lane playing: melody and middle use both XY motors."""
    if lane == BASS:
        return Chord((None, None, pitch), 0.0, seconds)
    return Chord((pitch,), 0.0, seconds)


def _lane_range(lane: int, profile: MachineProfile):
    if lane == BASS:
        if profile.z_steps_per_mm is None or not profile.z_voice:
            return None
        try:
            return motion.z_pitch_range(profile)
        except SafetyError:
            return None  # this machine's Z is too slow for a usable range
    return motion.playable_pitch_range(profile)


def lane_limits(profile: MachineProfile) -> list:
    """Per lane: whether it can play, its pitch range, and each pitch's shortest playable note."""
    limits = []
    for lane in range(LANE_COUNT):
        bounds = _lane_range(lane, profile)
        if bounds is None:
            limits.append({"lane": lane, "available": False, "low": None, "high": None, "min_seconds": {}})
            continue
        low, high = bounds
        minimum = {pitch: motion.minimum_chord_seconds(_lone_chord(lane, pitch, 0.0), profile) for pitch in range(low, high + 1)}
        limits.append({"lane": lane, "available": True, "low": low, "high": high, "min_seconds": minimum})
    return limits


# --- Checking ---


def _note_problem(note: ScoreNote, score: Score, limits: list) -> str | None:
    lane = limits[note.lane]
    if not lane["available"]:
        return "the bass lane (Z motor) cannot play on this printer setup"
    if not lane["low"] <= note.pitch <= lane["high"]:
        return f"{motion.note_name(note.pitch)} is outside the {LANE_NAMES[note.lane]} range"
    if score.seconds(note.length) < lane["min_seconds"][note.pitch]:
        return f"{motion.note_name(note.pitch)} is too short for the printer to reach its pitch"
    return None


def _overlaps(score: Score) -> set:
    clashing = set()
    for lane in range(LANE_COUNT):
        indexed = sorted((note.start, index) for index, note in enumerate(score.notes) if note.lane == lane)
        for (_, before), (_, after) in zip(indexed, indexed[1:]):
            if score.notes[after].start < score.notes[before].end:
                clashing.update((before, after))
    return clashing


def _chord_pitches(sounding: dict) -> tuple:
    """Positions are (motor A, motor B, Z). An empty middle copies the melody; bass alone leaves XY still."""
    top = sounding.get(MELODY, sounding.get(MIDDLE))
    middle = sounding.get(MIDDLE) if MELODY in sounding else None
    bass = sounding.get(BASS)
    if bass is None:
        return () if top is None else ((top,) if middle is None else (top, middle))
    return (top, middle, bass)  # a missing middle is None, so each layout decides what motor B does


def segments(score: Score, indexes: list) -> list:
    """Splits the chosen notes into spans where the set of sounding notes stays the same."""
    edges = sorted({tick for index in indexes for tick in (score.notes[index].start, score.notes[index].end)})
    spans = []
    for start, end in zip(edges, edges[1:]):
        sounding = [index for index in indexes if score.notes[index].start <= start < score.notes[index].end]
        if sounding:
            pitches = _chord_pitches({score.notes[index].lane: score.notes[index].pitch for index in sounding})
            spans.append((Chord(pitches, score.seconds(start), score.seconds(end - start)), sounding))
    return spans


def _span_problems(score: Score, playable: list, profile: MachineProfile) -> list:
    problems = []
    for chord, sounding in segments(score, playable):
        if chord.duration < motion.minimum_chord_seconds(chord, profile):
            problems += [Problem(index, "where lanes overlap, this part is too short to play") for index in sounding]
    return problems


def check(score: Score, profile: MachineProfile) -> CheckResult:
    limits = lane_limits(profile)
    problems = [Problem(index, "notes in one lane cannot overlap") for index in sorted(_overlaps(score))]
    playable = []
    for index, note in enumerate(score.notes):
        reason = _note_problem(note, score, limits)
        if reason:
            problems.append(Problem(index, reason))
        else:
            playable.append(index)
    problems += _span_problems(score, playable, profile)
    seconds = score.seconds(max((note.end for note in score.notes), default=0))
    if seconds > profile.max_song_seconds:
        problems.append(Problem(None, f"the song is {seconds:.0f} s long; the limit is {profile.max_song_seconds:.0f} s"))
    return CheckResult(problems, seconds)


def chords_for_planning(score: Score, profile: MachineProfile) -> list:
    """Chords for the planner. Refuses a score with any problem, so nothing is clipped or dropped."""
    result = check(score, profile)
    if result.problems:
        raise SafetyError(result.problems[0].reason)
    if not score.notes:
        raise SafetyError("the song has no notes to play")
    return [chord for chord, _ in segments(score, list(range(len(score.notes))))]


# --- MIDI ---


def _variable_length(value: int) -> bytes:
    groups = [value & 0x7F]
    value >>= 7
    while value:
        groups.insert(0, (value & 0x7F) | 0x80)
        value >>= 7
    return bytes(groups)


def to_midi(score: Score) -> bytes:
    """A format 0 file. Each lane is its own channel, and a text marker lets an import keep the lanes."""
    events = [(0, 0, bytes((META, META_TEXT, len(SCORE_MARKER))) + SCORE_MARKER)]
    tempo = round(MICROSECONDS_PER_MINUTE / score.bpm).to_bytes(TEMPO_BYTES, "big")
    events.append((0, 0, bytes((META, META_TEMPO, TEMPO_BYTES)) + tempo))
    for note in score.notes:
        events.append((note.end, 1, bytes((NOTE_OFF | note.lane, note.pitch, 0))))  # offs first at a shared tick
        events.append((note.start, 2, bytes((NOTE_ON | note.lane, note.pitch, EXPORT_VELOCITY))))
    body = bytearray()
    now = 0
    for tick, _, data in sorted(events, key=lambda event: (event[0], event[1])):
        body += _variable_length(tick - now) + data
        now = tick
    body += _variable_length(0) + bytes((META, META_END, 0))
    header = b"MThd" + struct.pack(">IHHH", MIDI_HEADER_LENGTH, 0, 1, TICKS_PER_BEAT)
    return header + b"MTrk" + struct.pack(">I", len(body)) + bytes(body)


def _clamped_bpm(bpm: float) -> int:
    return min(max(round(bpm), MIN_BPM), MAX_BPM)


def _own_file_notes(notes: list, bpm: int) -> list:
    timing = Score(bpm, ())
    return [ScoreNote(note.channel, note.pitch, timing.ticks(note.start), timing.ticks(note.duration)) for note in notes]


def _lane_ranges(profile: MachineProfile, lanes: int) -> list:
    xy = motion.playable_pitch_range(profile)
    return [xy, xy, motion.z_pitch_range(profile)][:lanes] if lanes == LANE_COUNT else [xy, xy]


NATIVE_RANGE = (24, 95)  # Bambu's built-in tone range; see native.py


def _imported_notes(notes: list, bpm: int, profile: MachineProfile, native: bool = False) -> tuple:
    if native:
        lanes, ranges = LANE_COUNT, [NATIVE_RANGE] * LANE_COUNT
    else:
        lanes = LANE_COUNT if profile.z_steps_per_mm is not None else LANE_COUNT - 1
        ranges = _lane_ranges(profile, lanes)
    reduced = melody.reduce_to_lanes(notes, lanes)
    xy_low, xy_high = ranges[MELODY]
    transpose = melody.best_transpose([pitch for lane, pitch, _, _ in reduced if lane != BASS], xy_low, xy_high)
    timing = Score(bpm, ())
    result, folded = [], 0
    for lane, pitch, start, duration in reduced:
        low, high = ranges[lane]
        final = melody.fold(pitch + transpose, low, high)
        folded += final != pitch + transpose
        result.append(ScoreNote(lane, final, timing.ticks(start), max(timing.ticks(duration), 1)))
    return result, transpose, folded


def from_midi(data: bytes, profile: MachineProfile, native: bool = False) -> Imported:
    """Our own files keep their lanes. Any other file is reduced to lanes and moved into range by octaves."""
    notes = midi.parse_midi(data)
    bpm = _clamped_bpm(midi.first_tempo_bpm(data))
    if SCORE_MARKER in data and all(note.channel < LANE_COUNT for note in notes):
        return Imported(Score(bpm, tuple(sorted(_own_file_notes(notes, bpm)))), 0, 0)
    imported, transpose, folded = _imported_notes(notes, bpm, profile, native)
    return Imported(Score(bpm, tuple(sorted(imported))), transpose, folded)


# --- Saved song names ---


def clean_name(name: str) -> str:
    """A saved song's file name. Refused rather than changed, so the user sees why."""
    if not isinstance(name, str) or not name.strip():
        raise ValueError("give the song a name")
    if len(name) > MAX_NAME_CHARACTERS or not NAME_PATTERN.fullmatch(name):
        raise ValueError(f"names use letters, digits, spaces, - and _, up to {MAX_NAME_CHARACTERS} characters")
    if any(word in name.lower() for word in BLOCKED_NAME_WORDS):
        raise ValueError("names cannot contain conf, cert or secret, because OrcaSlicer blocks those paths")
    return name


def _moved(written: Score, octaves: int) -> Score:
    shift = octaves * OCTAVE
    return Score(written.bpm, tuple(sorted(
        ScoreNote(note.lane, note.pitch + shift, note.start, note.length) for note in written.notes
    )))


def shift_octaves(written: Score, profile: MachineProfile, target: int) -> tuple:
    """Moves the whole song toward target octaves, stopping at the furthest shift that still plays cleanly."""
    if target == 0 or not written.notes or check(written, profile).problems:
        return written, 0
    step = 1 if target > 0 else -1
    for octaves in range(target, 0, -step):
        moved = _moved(written, octaves)
        in_midi = all(LOWEST_PITCH <= note.pitch <= HIGHEST_PITCH for note in moved.notes)
        if in_midi and not check(moved, profile).problems:
            return moved, octaves
    return written, 0
