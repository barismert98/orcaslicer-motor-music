"""From MIDI bytes to finished, gate-checked G-code."""
from __future__ import annotations

from dataclasses import dataclass, replace

from . import gcode, melody, midi, motion, score, tuning
from .limits import MachineProfile
from .midi import Note

TUNING_NOTES = 4
TUNING_NOTE_SECONDS = 1.0  # long enough for a phone tuner to settle
TUNING_GAP_SECONDS = 0.2
TUNING_TITLE = "tuning tone A4"
Z_TUNING_TITLE = "Z tuning tone"
# The plugin's own first melody, written for it. (pitch, beats) per lane, no bass, so the nozzle stays off the plate.
FIRST_MELODY_BPM = 120
FIRST_MELODY = (
    (64, 0.5), (69, 0.5), (71, 1), (67, 0.5), (64, 0.5), (62, 1),
    (67, 0.5), (71, 0.5), (74, 1), (71, 1.5), (69, 0.5),
    (72, 0.5), (69, 0.5), (66, 1), (69, 0.5), (67, 0.5), (64, 1),
    (62, 0.5), (66, 0.5), (69, 0.5), (72, 0.5), (67, 2),
)
FIRST_MIDDLE = ((52, 2), (55, 2), (55, 2), (50, 2), (57, 2), (52, 2), (50, 2), (55, 2))


@dataclass(frozen=True)
class Song:
    gcode: str
    seconds: float
    music_seconds: float
    notes: list
    transpose: int
    folded: int
    dropped: int
    low_pitch: int
    high_pitch: int


def _lane_notes(lane: int, line: tuple) -> list:
    """Back-to-back notes for one lane, from (pitch, beats) pairs."""
    notes, start = [], 0
    for pitch, beats in line:
        length = round(beats * score.TICKS_PER_BEAT)
        notes.append(score.ScoreNote(lane, pitch, start, length))
        start += length
    return notes


def first_melody() -> score.Score:
    """A short two-lane tune, so a first run needs no MIDI file."""
    return score.Score(
        FIRST_MELODY_BPM,
        tuple(sorted(_lane_notes(score.MELODY, FIRST_MELODY) + _lane_notes(score.MIDDLE, FIRST_MIDDLE))),
    )


def _finish(plan: motion.Plan, notes: list, transpose: int, folded: int, title: str, profile: MachineProfile) -> Song:
    low, high = motion.playable_pitch_range(profile)
    return Song(
        gcode=gcode.build(plan, profile, title),
        seconds=gcode.estimate_seconds(plan, profile),
        music_seconds=motion.estimate_music_seconds(plan, profile),
        notes=notes,
        transpose=transpose,
        folded=folded,
        dropped=plan.dropped_notes,
        low_pitch=low,
        high_pitch=high,
    )


def _one_voice(notes: list, title: str, profile: MachineProfile) -> Song:
    low, high = motion.playable_pitch_range(profile)
    fitted = melody.fit_range(melody.reduce_to_melody(notes), low, high)
    plan = motion.plan(fitted.notes, profile)
    played = [replace(note, channel=0) for note in fitted.notes]
    return _finish(plan, played, fitted.transpose, fitted.folded, title, profile)


def _played_notes(chords: list) -> list:
    return [
        Note(pitch, chord.start, chord.duration, voice)
        for chord in chords
        for voice, pitch in enumerate(chord.pitches)
    ]


def _two_voices(notes: list, title: str, profile: MachineProfile) -> Song:
    low, high = motion.playable_pitch_range(profile)
    fitted = melody.fit_chords(melody.reduce_to_two_voices(notes), low, high)
    plan = motion.plan_two_voices(fitted.chords, profile)
    return _finish(plan, _played_notes(fitted.chords), fitted.transpose, fitted.folded, title, profile)


def _three_voices(notes: list, title: str, profile: MachineProfile) -> Song:
    z_low, z_high = motion.z_pitch_range(profile)  # refuses an untuned Z before any work is done
    low, high = motion.playable_pitch_range(profile)
    fitted = melody.fit_chords(melody.reduce_to_voices(notes, 3), low, high)
    chords = melody.fit_third(fitted.chords, z_low, z_high)
    moved = sum(before.pitches != after.pitches for before, after in zip(fitted.chords, chords))
    plan = motion.plan_three_voices(chords, profile)
    return _finish(plan, _played_notes(chords), fitted.transpose, fitted.folded + moved, title, profile)


def build_score(written: score.Score, title: str, profile: MachineProfile) -> Song:
    """A song from the note editor. A score with any problem is refused, never trimmed."""
    chords = score.chords_for_planning(written, profile)
    has_bass = any(len(chord.pitches) > motion.THIRD_VOICE_INDEX for chord in chords)
    plan = motion.plan_three_voices(chords, profile) if has_bass else motion.plan_two_voices(chords, profile)
    played = [Note(n.pitch, written.seconds(n.start), written.seconds(n.length), n.lane) for n in written.notes]
    return _finish(plan, played, 0, 0, title, profile)


def build_song(midi_bytes: bytes, title: str, profile: MachineProfile, voices: int = 1) -> Song:
    """In the result, each note's channel holds the voice that plays it."""
    builders = {1: _one_voice, 2: _two_voices, 3: _three_voices}
    if voices not in builders:
        raise ValueError(f"voices must be 1, 2 or 3, got {voices}")
    return builders[voices](midi.parse_midi(midi_bytes), title, profile)


def build_tuning_tone(profile: MachineProfile) -> Song:
    """A repeated reference note, built with the steps value the tuner reading will correct."""
    step = TUNING_NOTE_SECONDS + TUNING_GAP_SECONDS
    notes = [Note(tuning.REFERENCE_PITCH, index * step, TUNING_NOTE_SECONDS, 0) for index in range(TUNING_NOTES)]
    return _finish(motion.plan(notes, profile), notes, 0, 0, TUNING_TITLE, profile)


def build_z_tuning_tone(profile: MachineProfile) -> Song:
    """A repeated Z move at a known speed. Its pitch reveals the Z motor's steps per mm."""
    text, seconds = gcode.build_z_tuning_tone(
        profile, Z_TUNING_TITLE, TUNING_NOTES, TUNING_NOTE_SECONDS, tuning.Z_REFERENCE_SPEED
    )
    music_seconds = TUNING_NOTES * (TUNING_NOTE_SECONDS + TUNING_GAP_SECONDS)
    return Song(text, seconds, music_seconds, [], 0, 0, 0, 0, 0)
