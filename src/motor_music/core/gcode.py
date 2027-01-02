"""Writes the planned moves as G-code.

Two start families: "bambu" follows Bambu's X1 machine G-code and is tested on the X1 Carbon.
"generic" uses only commands Marlin, Klipper and RepRapFirmware share: heaters off, home all, lift.
"""
from __future__ import annotations

import math

from . import safety
from .limits import START_GENERIC, MachineProfile
from .motion import Move, Plan, estimate_music_seconds, move_acceleration, note_frequency, note_name

PARK_SPEED = 100.0  # mm/s, lowered to the profile's cap on slower machines
LIFT_SPEED = 10.0  # mm/s, lowered to the profile's Z cap
GENERIC_STARTUP_SECONDS_ESTIMATE = 45.0  # homing all axes, often with a probe, then the lift
START_PAUSE_MS = 1000
STARTUP_SECONDS_ESTIMATE = 30.0  # bed lowering, XY homing and the first park
MILLISECONDS_PER_SECOND = 1000
SECONDS_PER_MINUTE = 60
MAX_TITLE_CHARACTERS = 80
UNPRINTABLE_MARK = "?"  # stands in for every character of a title that is not printable ASCII
Z_LIFT_FEED = 600  # 10 mm/s, inside the Z speed cap
Z_STARTUP_SECONDS_ESTIMATE = 20.0  # Z homing and lowering the bed to the start height
Z_TONE_GAP_SECONDS = 0.2


def _safe_title(title: str) -> str:
    """One short ASCII line: a song's name comes from the user's file and lands in a comment."""
    flattened = " ".join(title.split())
    return safety.NOT_PLAIN_TEXT.sub(UNPRINTABLE_MARK, flattened)[:MAX_TITLE_CHARACTERS]


def _acceleration_line(value: float) -> str:
    return f"M204 S{math.floor(value)}"  # rounded down, so it never passes a cap


def _z_home_lines(profile: MachineProfile, z_start: float) -> list:
    return [
        "; Z music: home Z with Bambu's own command at the bed center, then lower the bed clear.",
        "G28 Z P0",
        _acceleration_line(profile.z_acceleration),
        f"G1 Z{z_start:.3f} F{Z_LIFT_FEED}",
        "M400",
    ]


def _park_feed(profile: MachineProfile) -> int:
    return round(min(PARK_SPEED, profile.max_speed) * SECONDS_PER_MINUTE)


def _lift_feed(profile: MachineProfile) -> int:
    return round(min(LIFT_SPEED, profile.z_max_speed) * SECONDS_PER_MINUTE)


def _generic_start_lines(profile: MachineProfile, title: str) -> list:
    """Portable start. No M73 or vendor commands, because Klipper stops a print on an unknown command."""
    return [
        f"; Motor Music: {_safe_title(title)}",
        "; No extrusion, heaters off. All axes home, then the bed and nozzle move apart.",
        "M104 S0",
        "M140 S0",
        "M220 S100",
        "G90",
        "G28",
        _acceleration_line(min(profile.z_acceleration, profile.acceleration)),
        f"G1 Z{profile.z_start:.3f} F{_lift_feed(profile)}",
        _acceleration_line(profile.acceleration),
        f"G1 X{profile.x_center:.3f} Y{profile.y:.3f} F{_park_feed(profile)}",
        "M400",
        f"G4 P{START_PAUSE_MS}",
    ]


def start_lines(profile: MachineProfile, minutes_left: int, title: str, z_start: float | None = None) -> list:
    if profile.start_family == START_GENERIC:
        return _generic_start_lines(profile, title)  # it always homes Z and lifts to the start height
    lines = _common_start_lines(profile, minutes_left, title)
    if z_start is None:
        return lines
    pause = lines.pop()
    return [*lines, *_z_home_lines(profile, z_start), pause]


def _common_start_lines(profile: MachineProfile, minutes_left: int, title: str) -> list:
    return [
        f"; Motor Music: {_safe_title(title)}",
        "; No extrusion, heaters off. Bed lowers 30 mm, stopping on contact.",
        f"M73 P0 R{minutes_left}",
        "M104 S0",
        "M140 S0",
        "; Speed factor 100%, so the printer's speed mode cannot change the pitch.",
        "M220 S100",
        "M400",
        "G91",
        "; Low Z current while the bed moves, as in Bambu's own start sequence.",
        "M17 Z0.4",
        "G380 S2 Z30 F300",
        "G90",
        "M17 X1.2 Y1.2 Z0.75",
        "G28 X",
        _acceleration_line(profile.acceleration),
        f"G1 X{profile.x_center:.3f} Y{profile.y:.3f} F{_park_feed(profile)}",
        "M400",
        f"M400 P{START_PAUSE_MS}",
    ]


def _rest_lines(profile: MachineProfile, seconds: float) -> list:
    milliseconds = round(seconds * MILLISECONDS_PER_SECOND)
    if milliseconds <= 0:
        return []
    return [f"G4 P{milliseconds}"] if profile.start_family == START_GENERIC else [f"M400 P{milliseconds}"]


def _describe_pitch(pitch: int) -> str:
    return f"{note_name(pitch)} {note_frequency(pitch):.1f} Hz"


def _note_comment(move: Move) -> str:
    pitches = [pitch for pitch in (move.pitch, move.second_pitch, move.third_pitch) if pitch is not None]
    if len(pitches) == 1:
        return f"note {_describe_pitch(pitches[0])}"
    return "notes " + " + ".join(_describe_pitch(pitch) for pitch in pitches)


def _note_lines(move: Move, profile: MachineProfile) -> list:
    feed = move.speed * SECONDS_PER_MINUTE
    axes = f"X{move.x_to:.3f}"
    if move.y_to is not None:
        axes += f" Y{move.y_to:.3f}"
    if move.z_to is not None:
        axes += f" Z{move.z_to:.3f}"
    return [f"G1 {axes} F{feed:.1f} ; {_note_comment(move)}", "M400", *_rest_lines(profile, move.rest_after)]


def end_lines(profile: MachineProfile) -> list:
    park = [f"G1 X{profile.x_center:.3f} Y{profile.y:.3f} F{_park_feed(profile)}", "M400"]
    if profile.start_family == START_GENERIC:
        return park
    return [
        *park,
        "M17 X0.8 Y0.8 Z0.5",
        "M73 P100 R0",
    ]


def _startup_seconds(profile: MachineProfile, with_z: bool) -> float:
    if profile.start_family == START_GENERIC:
        return GENERIC_STARTUP_SECONDS_ESTIMATE
    return STARTUP_SECONDS_ESTIMATE + (Z_STARTUP_SECONDS_ESTIMATE if with_z else 0.0)


def estimate_seconds(result: Plan, profile: MachineProfile) -> float:
    return _startup_seconds(profile, result.z_start is not None) + estimate_music_seconds(result, profile)


def build_z_tuning_tone(profile: MachineProfile, title: str, notes: int, seconds_each: float, reference_speed: float) -> tuple:
    """Up-and-down runs at one known Z speed. Returns the file text and an estimated duration."""
    z_start = profile.z_start
    travel = reference_speed * (seconds_each - reference_speed / profile.z_acceleration)
    feed = reference_speed * SECONDS_PER_MINUTE
    if reference_speed > profile.z_max_speed:
        raise safety.SafetyError("this printer's Z is too slow for the Z tuning tone")
    lines = [*start_lines(profile, 1, title, z_start), _acceleration_line(profile.z_acceleration)]
    for index in range(notes):
        target = z_start + travel if index % 2 == 0 else z_start
        lines += [f"G1 X{profile.x_center:.3f} Y{profile.y:.3f} Z{target:.3f} F{feed:.1f} ; Z tuning tone", "M400"]
        lines += _rest_lines(profile, Z_TONE_GAP_SECONDS)
    lines += end_lines(profile)
    text = "\n".join(lines) + "\n"
    safety.check_gcode(text, profile)
    return text, _startup_seconds(profile, True) + notes * (seconds_each + Z_TONE_GAP_SECONDS)


def build(result: Plan, profile: MachineProfile, title: str) -> str:
    """Returns the full file text. It must pass the safety gate before it can leave this function."""
    minutes_left = max(1, round(estimate_seconds(result, profile) / SECONDS_PER_MINUTE))
    lines = start_lines(profile, minutes_left, title, result.z_start)
    lines.extend(_rest_lines(profile, result.lead_in))
    current = next(line for line in reversed(lines) if line.startswith("M204"))
    for move in result.moves:
        wanted = _acceleration_line(move_acceleration(move, profile))
        if wanted != current:
            lines.append(wanted)
            current = wanted
        lines.extend(_note_lines(move, profile))
    lines.extend(end_lines(profile))
    text = "\n".join(lines) + "\n"
    safety.check_gcode(text, profile)
    return text
