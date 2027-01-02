"""Builds a machine profile from OrcaSlicer's printer preset and the structure the user picks.

The structure decides how the music moves the motors. The bed size and speed limits come from the
preset. The start sequence is the tested Bambu one on the X1 Carbon, and a portable one everywhere
else (heaters off, home all axes, lift, then play), so no printer-specific commands are needed.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, replace

from .kinematics import Kinematics
from .limits import (
    FULL_STEPS_PER_MM_ESTIMATE, HARD_MAX_ACCELERATION, HARD_MAX_SPEED, NO_START, START_BAMBU, START_GENERIC,
    X1C_BED_DEPTH, X1C_BED_HEIGHT, X1C_BED_WIDTH, MachineProfile,
)

STRUCTURES = {"corexy": Kinematics.COREXY, "cartesian": Kinematics.CARTESIAN, "corexz": Kinematics.COREXZ}
PRESET_STRUCTURES = {"corexy": "corexy", "hbot": "corexy", "i3": "cartesian"}
DEFAULT_STRUCTURE = "corexy"
TESTED_MODEL = "Bambu Lab X1 Carbon"
TESTED_STRUCTURE = "corexy"
TESTED_NOZZLE = 0.4
TESTED_BED = frozenset({(0.0, 0.0), (X1C_BED_WIDTH, 0.0), (X1C_BED_WIDTH, X1C_BED_DEPTH), (0.0, X1C_BED_DEPTH)})

EDGE_KEEP_OUT = 40.0  # the music box stays this far inside every bed edge
MIN_BOX = 80.0  # narrower than this and long notes would reverse too often
Z_WINDOW_FLOOR = 40.0
Z_WINDOW_CEILING_GAP = 70.0
PLUGIN_MAX_SPEED = 150.0
PLUGIN_MIN_SPEED = 20.0
PLUGIN_ACCELERATION = 2000.0
MIN_VOLUME, DEFAULT_VOLUME, MAX_VOLUME = 0, 50, 100  # 50 is the tested setting
QUIET_ACCELERATION = 1000.0
QUIET_MAX_SPEED = 100.0
VOLUME_PER_OCTAVE = 25  # each quarter of the slider away from the middle asks for one octave
PLUGIN_Z_MAX_SPEED = 15.0
PLUGIN_Z_MIN_SPEED = 3.0
PLUGIN_Z_ACCELERATION = 500.0
MAX_SONG_SECONDS = 300.0
MIN_PLATEAU_SECONDS = 0.03
NUMBER = re.compile(r"-?\d+(?:\.\d+)?")
UNREADABLE = 0.0  # no printer has a size or a limit of 0, so nothing read as this can lead to a file
FALLBACK = {  # the X1 Carbon, for a preset value OrcaSlicer does not report
    "printable_area": "0x0,256x0,256x256,0x256",
    "printable_height": "250",
    "machine_max_speed_x": "500",
    "machine_max_speed_y": "500",
    "machine_max_speed_z": "20",
    "machine_max_acceleration_x": "20000",
    "machine_max_acceleration_y": "20000",
    "machine_max_acceleration_z": "500",
}


@dataclass(frozen=True)
class PrinterSettings:
    name: str
    bed_corners: tuple
    height: float
    speed_x: float
    speed_y: float
    speed_z: float
    acceleration_x: float
    acceleration_y: float
    acceleration_z: float
    # What decides whether the preset is the tested printer: only values OrcaSlicer reported, never a fallback.
    reported_structure: str = ""
    nozzle: float | None = None
    missing: tuple = ()

    @property
    def bed_width(self) -> float:
        return max(x for x, _ in self.bed_corners)

    @property
    def bed_depth(self) -> float:
        return max(y for _, y in self.bed_corners)


def _first_number(text) -> float:
    match = NUMBER.search(str(text))
    return float(match.group()) if match else UNREADABLE


def _corners(text: str) -> tuple:
    """Empty for a text that cannot be read, which no check of the bed accepts."""
    points = []
    for part in str(text).split(","):
        x, _, y = part.partition("x")
        try:
            points.append((float(x), float(y)))
        except ValueError:
            return ()
    return tuple(points)


def settings_from_preset(value_of) -> PrinterSettings:
    """value_of(key) returns the preset's text for a key, or None when OrcaSlicer has no value."""
    def read(key):
        value = value_of(key)
        if value is None:
            missing.append(key)
            return FALLBACK[key]
        return value

    missing: list = []
    nozzle = value_of("nozzle_diameter")
    settings = PrinterSettings(
        name=value_of("printer_model") or "",
        bed_corners=_corners(read("printable_area")),
        height=_first_number(read("printable_height")),
        speed_x=_first_number(read("machine_max_speed_x")),
        speed_y=_first_number(read("machine_max_speed_y")),
        speed_z=_first_number(read("machine_max_speed_z")),
        acceleration_x=_first_number(read("machine_max_acceleration_x")),
        acceleration_y=_first_number(read("machine_max_acceleration_y")),
        acceleration_z=_first_number(read("machine_max_acceleration_z")),
        reported_structure=value_of("printer_structure") or "",
        nozzle=None if nozzle is None else _first_number(nozzle),
    )
    return replace(settings, missing=tuple(missing))


def structure_from_preset(value_of) -> str:
    return PRESET_STRUCTURES.get(value_of("printer_structure") or "", DEFAULT_STRUCTURE)


def differences_from_tested(settings: PrinterSettings) -> list:
    """What an X1 Carbon preset has that the tested printer does not. Empty means it is that printer."""
    checks = {
        "bed size": frozenset(settings.bed_corners) == TESTED_BED and "printable_area" not in settings.missing,
        "height": settings.height == X1C_BED_HEIGHT and "printable_height" not in settings.missing,
        "nozzle": settings.nozzle == TESTED_NOZZLE,
        "printer structure": PRESET_STRUCTURES.get(settings.reported_structure) == TESTED_STRUCTURE,
    }
    return [name for name, same in checks.items() if not same]


def is_tested(settings: PrinterSettings, structure: str) -> bool:
    return settings.name == TESTED_MODEL and structure == TESTED_STRUCTURE and not differences_from_tested(settings)


def _check_bed(settings: PrinterSettings) -> None:
    xs = sorted({x for x, _ in settings.bed_corners})
    ys = sorted({y for _, y in settings.bed_corners})
    if len(settings.bed_corners) != 4 or len(xs) != 2 or len(ys) != 2 or xs[0] != 0 or ys[0] != 0:
        raise ValueError("Motor Music needs a rectangular bed that starts at 0,0")
    if min(xs[1], ys[1]) - 2 * EDGE_KEEP_OUT < MIN_BOX:
        raise ValueError("the bed is too small for Motor Music")


def build_profile(settings: PrinterSettings, structure: str) -> MachineProfile:
    """A profile that stays inside both the preset's limits and the plugin's own caps."""
    if structure not in STRUCTURES:
        raise ValueError("structure must be corexy, cartesian or corexz")
    _check_bed(settings)
    width, depth = settings.bed_width, settings.bed_depth
    z_max_speed = min(PLUGIN_Z_MAX_SPEED, settings.speed_z)
    return MachineProfile(
        x_min=EDGE_KEEP_OUT,
        x_max=width - EDGE_KEEP_OUT,
        y=depth / 2,
        y_min=EDGE_KEEP_OUT,
        y_max=depth - EDGE_KEEP_OUT,
        min_speed=PLUGIN_MIN_SPEED,
        max_speed=min(PLUGIN_MAX_SPEED, settings.speed_x, settings.speed_y),
        acceleration=min(PLUGIN_ACCELERATION, settings.acceleration_x, settings.acceleration_y),
        full_steps_per_mm=FULL_STEPS_PER_MM_ESTIMATE,
        max_song_seconds=MAX_SONG_SECONDS,
        min_plateau_seconds=MIN_PLATEAU_SECONDS,
        kinematics=STRUCTURES[structure],
        z_min=Z_WINDOW_FLOOR,
        z_max=settings.height - Z_WINDOW_CEILING_GAP,
        z_min_speed=min(PLUGIN_Z_MIN_SPEED, z_max_speed / 2),
        z_max_speed=z_max_speed,
        z_acceleration=min(PLUGIN_Z_ACCELERATION, settings.acceleration_z),
        bed_width=width,
        bed_depth=depth,
        bed_height=settings.height,
        start_family=START_BAMBU if is_tested(settings, structure) else START_GENERIC,
        z_voice=structure != "corexz",
    )


def listening_profile(structure: str) -> MachineProfile:
    """The X1 Carbon's box, for writing and listening with a preset the music could not use. It makes no file."""
    return replace(build_profile(settings_from_preset(lambda _key: None), structure), start_family=NO_START)


def check_volume(value) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not MIN_VOLUME <= value <= MAX_VOLUME:
        raise ValueError(f"volume must be a whole number from {MIN_VOLUME} to {MAX_VOLUME}")
    return value


def _along(quiet: float, middle: float, loud: float, volume: int) -> float:
    """Straight lines from quiet to the middle setting, and from there to the machine's limit."""
    if volume <= DEFAULT_VOLUME:
        return quiet + (middle - quiet) * volume / DEFAULT_VOLUME
    return middle + (loud - middle) * (volume - DEFAULT_VOLUME) / (MAX_VOLUME - DEFAULT_VOLUME)


def with_volume(profile: MachineProfile, settings: PrinterSettings, volume) -> MachineProfile:
    """Speed and acceleration for a volume. At 100 they are the preset's own limits, the machine's."""
    check_volume(volume)
    if volume == DEFAULT_VOLUME:
        return profile
    loud_acceleration = max(profile.acceleration, min(settings.acceleration_x, settings.acceleration_y, HARD_MAX_ACCELERATION))
    loud_speed = max(profile.max_speed, min(settings.speed_x, settings.speed_y, HARD_MAX_SPEED))
    acceleration = _along(min(QUIET_ACCELERATION, profile.acceleration), profile.acceleration, loud_acceleration, volume)
    speed = _along(min(QUIET_MAX_SPEED, profile.max_speed), profile.max_speed, loud_speed, volume)
    return replace(profile, acceleration=acceleration, max_speed=speed)


def target_octaves(volume: int) -> int:
    """How far the song should move: up when louder, down when quieter. The editor stops where it still plays."""
    return round((check_volume(volume) - DEFAULT_VOLUME) / VOLUME_PER_OCTAVE)
