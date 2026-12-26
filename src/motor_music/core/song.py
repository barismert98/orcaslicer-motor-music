"""From MIDI bytes to finished, gate-checked G-code."""
from __future__ import annotations

import struct
from dataclasses import dataclass, replace

from . import gcode, melody, midi, motion, score, tuning
from .limits import MachineProfile
from .midi import Note

TUNING_NOTES = 4
TUNING_NOTE_SECONDS = 1.0  # long enough for a phone tuner to settle
TUNING_GAP_SECONDS = 0.2
TUNING_TITLE = "tuning tone A4"
Z_TUNING_TITLE = "Z tuning tone"
# Melody, middle and bass. The bass is low enough for the Z motor on most machines.
BUILTIN_CHORDS = ((72, 64, 48), (71, 62, 43), (69, 60, 45), (67, 59, 40), (65, 57, 41), (67, 60, 48))
BUILTIN_CHORD_COUNT = len(BUILTIN_CHORDS)
BUILTIN_TICKS_PER_BEAT = 480
BUILTIN_CHORD_TICKS = 1152  # 1.2 s at the MIDI default of 120 BPM
BUILTIN_VELOCITY = 80
BUILTIN_MAX_SECONDS = 10.0
NOTE_ON_STATUS, NOTE_OFF_STATUS = 0x90, 0x80
END_OF_TRACK = bytes((0xFF, 0x2F, 0x00))
MIDI_HEADER_LENGTH = 6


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


def _variable_length(value: int) -> bytes:
    groups = [value & 0x7F]
    value >>= 7
    while value:
        groups.insert(0, (value & 0x7F) | 0x80)
        value >>= 7
    return bytes(groups)


def builtin_test_midi() -> bytes:
    """A short three-part progression, so the whole test can be run without a MIDI file."""
    events = bytearray()
    for chord in BUILTIN_CHORDS:
        for pitch in chord:
            events += _variable_length(0) + bytes((NOTE_ON_STATUS, pitch, BUILTIN_VELOCITY))
        for index, pitch in enumerate(chord):
            delta = BUILTIN_CHORD_TICKS if index == 0 else 0
            events += _variable_length(delta) + bytes((NOTE_OFF_STATUS, pitch, 0))
    events += _variable_length(0) + END_OF_TRACK
    header = b"MThd" + struct.pack(">IHHH", MIDI_HEADER_LENGTH, 0, 1, BUILTIN_TICKS_PER_BEAT)
    return header + b"MTrk" + struct.pack(">I", len(events)) + bytes(events)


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
