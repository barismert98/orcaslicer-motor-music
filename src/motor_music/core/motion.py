"""Turns melody lines into head moves. Each note stops fully, so its timing is predictable."""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from . import kinematics
from .errors import SafetyError
from .limits import MachineProfile
from .melody import Chord

A4_PITCH = 69
A4_HERTZ = 440.0
SEMITONES_PER_OCTAVE = 12
LOWEST_MIDI_PITCH, HIGHEST_MIDI_PITCH = 0, 127
NOTE_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
TIME_EPSILON = 1e-6
DIRECTION_EPSILON = 1e-9
BOUNDARY_MARGIN = 1e-6  # keeps rounding from placing a move a hair outside the box
MOTOR_DIRECTIONS = ((1, 1), (1, -1), (-1, 1), (-1, -1))
Z_DIRECTIONS = (1, -1)
THIRD_VOICE_INDEX = 2
Z_NOT_TUNED_MESSAGE = "Three voices need the Z motor tuned first. Use the Z tuning file."


@dataclass(frozen=True)
class Move:
    x_from: float
    x_to: float
    speed: float
    pitch: int
    rest_after: float = 0.0
    y_from: float | None = None
    y_to: float | None = None
    second_pitch: int | None = None
    z_from: float | None = None
    z_to: float | None = None
    third_pitch: int | None = None


@dataclass(frozen=True)
class Plan:
    moves: list
    lead_in: float
    dropped_notes: int
    z_start: float | None = None


def note_frequency(pitch: int) -> float:
    return A4_HERTZ * 2 ** ((pitch - A4_PITCH) / SEMITONES_PER_OCTAVE)


def note_speed(pitch: int, profile: MachineProfile) -> float:
    return note_frequency(pitch) / profile.full_steps_per_mm


def z_note_speed(pitch: int, profile: MachineProfile) -> float:
    if profile.z_steps_per_mm is None:
        raise SafetyError(Z_NOT_TUNED_MESSAGE)
    return note_frequency(pitch) / profile.z_steps_per_mm


def note_name(pitch: int) -> str:
    octave = pitch // SEMITONES_PER_OCTAVE - 1
    return f"{NOTE_NAMES[pitch % SEMITONES_PER_OCTAVE]}{octave}"


def _pitches_between(speed_of, low_speed: float, high_speed: float) -> list:
    return [
        pitch
        for pitch in range(LOWEST_MIDI_PITCH, HIGHEST_MIDI_PITCH + 1)
        if low_speed <= speed_of(pitch) <= high_speed
    ]


def playable_pitch_range(profile: MachineProfile) -> tuple:
    playable = _pitches_between(lambda pitch: note_speed(pitch, profile), profile.min_speed, profile.max_speed)
    if not playable:
        raise SafetyError("no pitch fits the profile's speed range")
    return playable[0], playable[-1]


def z_pitch_range(profile: MachineProfile) -> tuple:
    """The notes the Z motor can play. It is usually lower and narrower than the X and Y motors' range."""
    if profile.z_steps_per_mm is None:
        raise SafetyError(Z_NOT_TUNED_MESSAGE)
    playable = _pitches_between(lambda pitch: z_note_speed(pitch, profile), profile.z_min_speed, profile.z_max_speed)
    if len(playable) <= SEMITONES_PER_OCTAVE:
        raise SafetyError("the Z tuning leaves less than an octave of playable range")
    return playable[0], playable[-1]


def _effective_acceleration(profile: MachineProfile, z_fraction: float) -> float:
    """A move that includes Z is limited so that the Z axis stays under its own acceleration."""
    if abs(z_fraction) < DIRECTION_EPSILON:
        return profile.acceleration
    return min(profile.acceleration, profile.z_acceleration / abs(z_fraction))


def _travel(move: Move) -> tuple:
    """Path length and Z's signed part of it."""
    y_travel = move.y_to - move.y_from if move.y_to is not None else 0.0
    z_travel = move.z_to - move.z_from if move.z_to is not None else 0.0
    return math.hypot(move.x_to - move.x_from, y_travel, z_travel), z_travel


def move_acceleration(move: Move, profile: MachineProfile) -> float:
    """The path acceleration the file must set for this move."""
    distance, z_travel = _travel(move)
    return _effective_acceleration(profile, z_travel / distance if distance else 0.0)


def move_seconds(move: Move, profile: MachineProfile) -> float:
    """Trapezoid time for a move that starts and ends at rest."""
    distance, _ = _travel(move)
    return distance / move.speed + move.speed / move_acceleration(move, profile)


def estimate_music_seconds(result: Plan, profile: MachineProfile) -> float:
    return result.lead_in + sum(move_seconds(move, profile) + move.rest_after for move in result.moves)


def _minimum_note_seconds(speed: float, acceleration: float, profile: MachineProfile) -> float:
    """Shorter than this, the head would spend too little time at speed for the pitch to sound."""
    return 2 * speed / acceleration + profile.min_plateau_seconds


def _note_moves(pitch: int, speed: float, length: float, x: float, profile: MachineProfile) -> list:
    """Splits a note into back-and-forth runs that all stay inside the box."""
    moves: list = []
    remaining = length
    minimum = _minimum_note_seconds(speed, profile.acceleration, profile)
    while remaining >= minimum - TIME_EPSILON:
        room_left, room_right = x - profile.x_min, profile.x_max - x
        direction = -1 if room_left > room_right else 1
        distance = min(speed * (remaining - speed / profile.acceleration), max(room_left, room_right))
        target = x + direction * distance
        moves.append(Move(x, target, speed, pitch))
        remaining -= distance / speed + speed / profile.acceleration
        x = target
    return moves


def _check_content(has_notes: bool, song_end: float, profile: MachineProfile) -> None:
    if not has_notes:
        raise SafetyError("the song has no notes to play")
    if song_end > profile.max_song_seconds:
        raise SafetyError(f"the song is {song_end:.0f} s long; the limit is {profile.max_song_seconds:.0f} s")


def _check_song(pitches: list, song_end: float, profile: MachineProfile) -> None:
    _check_content(bool(pitches), song_end, profile)
    _check_xy_range(pitches, profile)


def _check_xy_range(pitches: list, profile: MachineProfile) -> None:
    low, high = playable_pitch_range(profile)
    for pitch in pitches:
        if not low <= pitch <= high:
            raise SafetyError(f"{note_name(pitch)} is outside the playable range {note_name(low)}..{note_name(high)}")


def _check_notes(notes: list, profile: MachineProfile) -> None:
    song_end = max((note.start + note.duration for note in notes), default=0.0)
    _check_song([note.pitch for note in notes], song_end, profile)


def _axis_room(position: float, direction: float, low: float, high: float) -> float:
    if direction > DIRECTION_EPSILON:
        return (high - position) / direction
    if direction < -DIRECTION_EPSILON:
        return (low - position) / direction
    return math.inf


def _room_along(position: tuple, direction: tuple, profile: MachineProfile) -> float:
    """How far the head can go along a unit direction before leaving the box or the Z window."""
    x, y, z = position
    ux, uy, uz = direction
    rooms = [_axis_room(x, ux, profile.x_min, profile.x_max), _axis_room(y, uy, profile.y_min, profile.y_max)]
    if z is not None:
        rooms.append(_axis_room(z, uz, profile.z_min, profile.z_max))
    return max(min(rooms) - BOUNDARY_MARGIN, 0.0)


def _next_leg(speeds: tuple, head: float, position: tuple, wanted: float, profile: MachineProfile) -> tuple:
    """Picks the motor directions that go furthest, then the ones that end nearest the center."""
    a, b, vz = speeds
    x, y, z = position
    best = None
    for sign_a, sign_b in MOTOR_DIRECTIONS:
        for sign_z in Z_DIRECTIONS if vz else (0,):
            vx, vy, vz_signed = kinematics.axis_velocity(profile.kinematics, sign_a * a, sign_b * b, sign_z * vz)
            ux, uy, uz = vx / head, vy / head, vz_signed / head
            distance = min(wanted, _room_along(position, (ux, uy, uz), profile))
            end = (x + ux * distance, y + uy * distance, None if z is None else z + uz * distance)
            off_center = math.hypot(end[0] - profile.x_center, end[1] - profile.y)
            score = (round(distance, 3), -off_center)
            if best is None or score > best[0]:
                best = (score, distance, end)
    return best[1:]


def _chord_speeds(chord: Chord, profile: MachineProfile) -> tuple:
    """Motor A plays the first pitch, B the second (a lone note plays on both), Z the third.

    A first pitch of None leaves X and Y still, so the bass can play alone.
    """
    first = chord.pitches[0]
    a = note_speed(first, profile) if first is not None else 0.0
    second = chord.pitches[1] if len(chord.pitches) > 1 else None
    b = note_speed(second, profile) if second is not None else kinematics.lone_partner_speed(profile.kinematics, a)
    vz = z_note_speed(chord.pitches[THIRD_VOICE_INDEX], profile) if len(chord.pitches) > THIRD_VOICE_INDEX else 0.0
    return a, b, vz


def _chord_motion(chord: Chord, profile: MachineProfile) -> tuple:
    """Motor speeds, head speed and the acceleration the whole move is limited to."""
    a, b, vz = _chord_speeds(chord, profile)
    head = math.hypot(*kinematics.axis_velocity(profile.kinematics, a, b, vz))
    return a, b, vz, head, _effective_acceleration(profile, vz / head)


def minimum_chord_seconds(chord: Chord, profile: MachineProfile) -> float:
    """The shortest chord the printer can play at pitch, for the note editor and its checks."""
    _, _, _, head, acceleration = _chord_motion(chord, profile)
    return _minimum_note_seconds(head, acceleration, profile)


def _chord_moves(chord: Chord, position: tuple, profile: MachineProfile) -> tuple:
    """Back-and-forth runs for one chord. Returns the moves and the final position."""
    a, b, vz, head, acceleration = _chord_motion(chord, profile)
    second = chord.pitches[1] if len(chord.pitches) > 1 else None
    third = chord.pitches[THIRD_VOICE_INDEX] if vz else None
    moves: list = []
    remaining = chord.duration
    minimum = _minimum_note_seconds(head, acceleration, profile)
    while remaining >= minimum - TIME_EPSILON:
        wanted = head * (remaining - head / acceleration)
        leg_position = (position[0], position[1], position[2] if vz else None)
        distance, end = _next_leg((a, b, vz), head, leg_position, wanted, profile)
        if distance <= 0:
            break
        moves.append(Move(
            position[0], end[0], head, chord.pitches[0], y_from=position[1], y_to=end[1], second_pitch=second,
            z_from=position[2] if vz else None, z_to=end[2], third_pitch=third,
        ))
        remaining -= distance / head + head / acceleration
        position = (end[0], end[1], end[2] if vz else position[2])
    return moves, position


def _plan_chords(chords: list, profile: MachineProfile, z_start: float | None) -> Plan:
    moves: list = []
    position = (profile.x_center, profile.y, z_start)
    dropped = 0
    previous_end = 0.0
    lead_in = 0.0
    for chord in sorted(chords, key=lambda item: item.start):
        new_moves, new_position = _chord_moves(chord, position, profile)
        if not new_moves:
            dropped += 1
            continue
        rest = max(chord.start - previous_end, 0.0)
        if moves:
            moves[-1] = replace(moves[-1], rest_after=rest)
        else:
            lead_in = rest
        moves.extend(new_moves)
        position = new_position
        previous_end = chord.start + chord.duration
    if not moves:
        raise SafetyError("every note is too short for the printer to reach its pitch")
    return Plan(moves, lead_in, dropped, z_start)


def _song_end(chords: list) -> float:
    return max((chord.start + chord.duration for chord in chords), default=0.0)


def plan_two_voices(chords: list, profile: MachineProfile) -> Plan:
    """Plans chords for a CoreXY machine. Pitches must already be in range: nothing is clipped here."""
    _check_song([pitch for chord in chords for pitch in chord.pitches], _song_end(chords), profile)
    return _plan_chords(chords, profile, None)


def plan_three_voices(chords: list, profile: MachineProfile) -> Plan:
    """Adds the Z motor as the third voice. The bed moves, so the file must home Z first."""
    if profile.z_steps_per_mm is None:
        raise SafetyError(Z_NOT_TUNED_MESSAGE)
    xy_pitches = [pitch for chord in chords for pitch in chord.pitches[:THIRD_VOICE_INDEX] if pitch is not None]
    _check_content(bool(chords), _song_end(chords), profile)
    _check_xy_range(xy_pitches, profile)
    low, high = z_pitch_range(profile)
    for chord in chords:
        for pitch in chord.pitches[THIRD_VOICE_INDEX:]:
            if not low <= pitch <= high:
                raise SafetyError(f"{note_name(pitch)} is outside the Z range {note_name(low)}..{note_name(high)}")
    return _plan_chords(chords, profile, profile.z_start)


def plan(notes: list, profile: MachineProfile) -> Plan:
    """Plans a single melody line. Pitches must already be in range: nothing is clipped here."""
    _check_notes(notes, profile)
    moves: list = []
    x = profile.x_center
    dropped = 0
    previous_end = 0.0
    lead_in = 0.0
    for note in sorted(notes, key=lambda item: item.start):
        speed = note_speed(note.pitch, profile)
        new_moves = _note_moves(note.pitch, speed, note.duration, x, profile)
        if not new_moves:
            dropped += 1
            continue
        rest = max(note.start - previous_end, 0.0)
        if moves:
            moves[-1] = replace(moves[-1], rest_after=rest)
        else:
            lead_in = rest
        moves.extend(new_moves)
        x = new_moves[-1].x_to
        previous_end = note.start + note.duration
    if not moves:
        raise SafetyError("every note is too short for the printer to reach its pitch")
    return Plan(moves, lead_in, dropped)
