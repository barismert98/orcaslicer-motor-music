"""Machine limits for the music planner. Values marked ESTIMATE are not confirmed on the printer."""
from __future__ import annotations

from dataclasses import dataclass

from .errors import SafetyError
from .kinematics import Kinematics

# No profile may come closer than this to a bed edge, or below this height, whatever the preset says.
HARD_EDGE = 20.0
HARD_Z_FLOOR = 30.0
HARD_Z_CEILING_GAP = 30.0
# Sanity ceilings for any profile. The volume slider's top setting may reach a preset's own limits,
# which are the machine's, so these sit just above common printers' published maximums.
HARD_MAX_SPEED = 600.0
HARD_MAX_ACCELERATION = 20000.0
HARD_MAX_Z_SPEED = 20.0
HARD_MAX_Z_ACCELERATION = 500.0
# The one printer the Bambu start sequence has run on. Its measures stand here, apart from any preset, so an
# edited preset cannot widen the box: a profile with that start must fit this printer.
X1C_BED_WIDTH, X1C_BED_DEPTH, X1C_BED_HEIGHT = 256.0, 256.0, 250.0
X1C_EDGE = 40.0
# The start sequences gcode.py can write. A profile with NO_START is for writing and listening: the gate refuses its files.
START_BAMBU, START_GENERIC, NO_START = "bambu", "generic", "none"
Z_START_ABOVE_WINDOW_FLOOR = 30.0  # leaves room to travel in both directions

# ESTIMATE: a 1.8 degree motor (200 full steps) on a 20-tooth GT2 pulley (40 mm per turn).
# Bambu publishes neither figure, so the first test run calibrates this with a tuner.
FULL_STEPS_PER_MM_ESTIMATE = 5.0


@dataclass(frozen=True)
class MachineProfile:
    """The region and rates music may use. Construction refuses anything outside the hard limits."""

    x_min: float
    x_max: float
    y: float
    y_min: float
    y_max: float
    min_speed: float
    max_speed: float
    acceleration: float
    full_steps_per_mm: float
    max_song_seconds: float
    min_plateau_seconds: float
    kinematics: Kinematics
    z_min: float
    z_max: float
    z_min_speed: float
    z_max_speed: float
    z_acceleration: float
    z_steps_per_mm: float | None = None  # unknown until the user tunes it
    bed_width: float = X1C_BED_WIDTH
    bed_depth: float = X1C_BED_DEPTH
    bed_height: float = X1C_BED_HEIGHT
    start_family: str = START_BAMBU  # which start and end sequence the file uses; see gcode.py
    z_voice: bool = True  # False where Z cannot play on its own, as on CoreXZ

    def __post_init__(self) -> None:
        if self.start_family == START_BAMBU:
            self._check_x1_carbon()
        if not HARD_EDGE <= self.x_min < self.x_max <= self.bed_width - HARD_EDGE:
            raise SafetyError(f"X range {self.x_min}..{self.x_max} comes closer than {HARD_EDGE} mm to the bed edge")
        if not HARD_EDGE <= self.y_min <= self.y <= self.y_max <= self.bed_depth - HARD_EDGE:
            raise SafetyError(f"Y range {self.y_min}..{self.y_max} around {self.y} comes closer than {HARD_EDGE} mm to the bed edge")
        if not 0 < self.min_speed < self.max_speed <= HARD_MAX_SPEED:
            raise SafetyError(f"speed range {self.min_speed}..{self.max_speed} is outside 0..{HARD_MAX_SPEED} mm/s")
        if not 0 < self.acceleration <= HARD_MAX_ACCELERATION:
            raise SafetyError(f"acceleration {self.acceleration} is outside 0..{HARD_MAX_ACCELERATION} mm/s^2")
        if self.full_steps_per_mm <= 0:
            raise SafetyError("full steps per mm must be positive")
        z_ceiling = self.bed_height - HARD_Z_CEILING_GAP
        if not HARD_Z_FLOOR <= self.z_min < self.z_max <= z_ceiling:
            raise SafetyError(f"Z window {self.z_min}..{self.z_max} is outside {HARD_Z_FLOOR}..{z_ceiling}")
        if not 0 < self.z_min_speed < self.z_max_speed <= HARD_MAX_Z_SPEED:
            raise SafetyError(f"Z speed range {self.z_min_speed}..{self.z_max_speed} is outside 0..{HARD_MAX_Z_SPEED}")
        if not 0 < self.z_acceleration <= HARD_MAX_Z_ACCELERATION:
            raise SafetyError(f"Z acceleration {self.z_acceleration} is outside 0..{HARD_MAX_Z_ACCELERATION}")

    def _check_x1_carbon(self) -> None:
        if (self.bed_width, self.bed_depth, self.bed_height) != (X1C_BED_WIDTH, X1C_BED_DEPTH, X1C_BED_HEIGHT):
            raise SafetyError(f"the X1 Carbon start is only for its {X1C_BED_WIDTH:g} x {X1C_BED_DEPTH:g} x {X1C_BED_HEIGHT:g} mm")
        inside_x = X1C_EDGE <= self.x_min and self.x_max <= X1C_BED_WIDTH - X1C_EDGE
        inside_y = X1C_EDGE <= self.y_min and self.y_max <= X1C_BED_DEPTH - X1C_EDGE
        if not (inside_x and inside_y):
            raise SafetyError(f"the music must stay {X1C_EDGE:g} mm inside the X1 Carbon's plate")

    @property
    def z_start(self) -> float:
        return self.z_min + Z_START_ABOVE_WINDOW_FLOOR

    @property
    def x_center(self) -> float:
        return (self.x_min + self.x_max) / 2


X1C = MachineProfile(
    x_min=40.0,
    x_max=216.0,
    y=128.0,
    y_min=40.0,
    y_max=216.0,
    min_speed=20.0,
    max_speed=150.0,
    acceleration=2000.0,
    full_steps_per_mm=FULL_STEPS_PER_MM_ESTIMATE,
    max_song_seconds=300.0,
    min_plateau_seconds=0.03,
    kinematics=Kinematics.COREXY,
    z_min=40.0,
    z_max=180.0,
    z_min_speed=3.0,
    z_max_speed=15.0,
    z_acceleration=500.0,
)
