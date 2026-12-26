"""The last gate before a file is written: an allow-list, so anything unexpected is refused."""
from __future__ import annotations

import math
import re

from .errors import SafetyError
from .limits import HARD_MAX_SPEED, MachineProfile

SECONDS_PER_MINUTE = 60.0
BED_LOWER_LINE = "G380 S2 Z30 F300"
HOME_LINE = "G28 X"
Z_HOME_LINE = "G28 Z P0"
HEATER_LINES = ("M104 S0", "M140 S0")
GENERIC_HOME_LINE = "G28"
GENERIC_FIXED_LINES = {"G90", "M220 S100", "M400", "M104 S0", "M140 S0", GENERIC_HOME_LINE}
GENERIC_PATTERN_LINES = (re.compile(r"G4 P\d+$"),)
FIXED_LINES = {
    "G90",
    "G91",
    "M17 Z0.4",
    "M17 X1.2 Y1.2 Z0.75",
    "M17 X0.8 Y0.8 Z0.5",
    "M220 S100",
    "M400",
    *HEATER_LINES,
    BED_LOWER_LINE,
    HOME_LINE,
    Z_HOME_LINE,
}
PATTERN_LINES = (re.compile(r"M400 P\d+$"), re.compile(r"M73 P\d+ R\d+$"))
ACCELERATION = re.compile(r"M204 S(\d+(?:\.\d+)?)$")
LINEAR_MOVE = re.compile(r"G1(?: |$)")
TONE_START, TONE_WAIT = "M1006 S1", "M1006 W"
TONE_SETUP_LINES = {"M17", "M400 S1"}
TONE_LINE = re.compile(r"M1006 A(\d+) B(\d+) L(\d+) C(\d+) D(\d+) M(\d+) E(\d+) F(\d+) N(\d+)$")
TONE_NOTE_MAX, TONE_UNITS_MAX, TONE_LEVEL_MAX = 72, 200, 100


def _fail(number: int, line: str, reason: str) -> None:
    raise SafetyError(f"line {number}: {line!r}: {reason}")


class _Gate:
    def __init__(self, profile: MachineProfile, native: bool = False) -> None:
        self.profile = profile
        self.native = native
        self.in_tones = False
        self.heaters_off: set = set()
        self.lowered = False
        self.homed = False
        self.z_homed = False
        self.relative = False
        self.position: dict = {}
        self.generic = profile.start_family == "generic"
        self.fixed_lines = GENERIC_FIXED_LINES if self.generic else FIXED_LINES
        self.pattern_lines = GENERIC_PATTERN_LINES if self.generic else PATTERN_LINES

    def check(self, number: int, line: str) -> None:
        if self.native and self._check_tone(number, line):
            return
        if self.in_tones:
            _fail(number, line, "only tone lines may run while the built-in tones play, so the head stays still")
        if LINEAR_MOVE.match(line):
            self._check_move(number, line)
            return
        acceleration = ACCELERATION.match(line)
        if acceleration:
            if float(acceleration.group(1)) > self.profile.acceleration:
                _fail(number, line, "acceleration is above the profile's cap")
        elif line in self.fixed_lines:
            self._track_state(number, line)
        elif not any(pattern.match(line) for pattern in self.pattern_lines):
            _fail(number, line, "command is not allowed")

    def _check_tone(self, number: int, line: str) -> bool:
        """True when the line is part of the built-in tone block and is within Bambu's ranges."""
        if line == TONE_START:
            if self.in_tones or not self.homed:
                _fail(number, line, "the tone block starts once, after homing")
            self.in_tones = True
            return True
        if line == TONE_WAIT:
            if not self.in_tones:
                _fail(number, line, "the tone block ends before it starts")
            self.in_tones = False
            return True
        if line in TONE_SETUP_LINES and not self.in_tones:
            return True
        match = TONE_LINE.match(line)
        if not match:
            return False
        if not self.in_tones:
            _fail(number, line, "tone lines belong inside the M1006 S1 to M1006 W block")
        notes = [int(match.group(i)) for i in (1, 4, 7)]
        units = [int(match.group(i)) for i in (2, 5, 8)]
        levels = [int(match.group(i)) for i in (3, 6, 9)]
        if max(notes) > TONE_NOTE_MAX or max(units) > TONE_UNITS_MAX or min(units) < 1 or max(levels) > TONE_LEVEL_MAX:
            _fail(number, line, "a tone value is outside Bambu's range")
        return True

    def _track_state(self, number: int, line: str) -> None:
        if line in HEATER_LINES:
            self.heaters_off.add(line)
        elif line == "G91":
            self.relative = True
        elif line == "G90":
            self.relative = False
        elif line == BED_LOWER_LINE:
            if self.lowered or not self.relative:
                _fail(number, line, "the bed may be lowered once, in relative mode")
            self.lowered = True
        elif line == HOME_LINE:
            self._check_ready_to_home(number, line)
        elif line == GENERIC_HOME_LINE:
            if self.heaters_off != set(HEATER_LINES):
                _fail(number, line, "both heaters must be commanded off before homing")
            self.homed = self.z_homed = True  # G28 on its own homes every axis, Z included
        elif line == Z_HOME_LINE:
            if not self.homed:
                _fail(number, line, "Z may be homed only after X and Y")
            self.z_homed = True

    def _check_ready_to_home(self, number: int, line: str) -> None:
        if self.heaters_off != set(HEATER_LINES):
            _fail(number, line, "both heaters must be commanded off before homing")
        if not self.lowered:
            _fail(number, line, "the bed must be lowered before homing")
        self.homed = True

    def _check_move(self, number: int, line: str) -> None:
        words = dict(self._words(number, line))
        if "Z" in words and not self.z_homed:
            _fail(number, line, "Z motion is not allowed without homing Z")
        if not self.homed:
            _fail(number, line, "a move comes before homing")
        if self.relative:
            _fail(number, line, "moves must be absolute")
        if "F" not in words or not ("X" in words or "Z" in words):
            _fail(number, line, "a move must state F and an axis")
        self._check_limits(number, line, words)
        self.position.update({axis: value for axis, value in words.items() if axis != "F"})

    def _check_limits(self, number: int, line: str, words: dict) -> None:
        profile = self.profile
        speed = words["F"] / SECONDS_PER_MINUTE
        if speed > HARD_MAX_SPEED:
            _fail(number, line, "speed is above the plugin's hard cap")
        for axis in "XY":
            if axis in words and self._axis_speed(axis, words, speed) > profile.max_speed:
                _fail(number, line, f"{axis} speed is above the profile's cap")
        if "X" in words and not profile.x_min <= words["X"] <= profile.x_max:
            _fail(number, line, "X is outside the safe box")
        if "Y" in words and not profile.y_min <= words["Y"] <= profile.y_max:
            _fail(number, line, "Y is outside the safe box")
        if "Z" in words:
            if not profile.z_min <= words["Z"] <= profile.z_max:
                _fail(number, line, "Z is outside its safe window")
            if self._z_speed(words, speed) > profile.z_max_speed:
                _fail(number, line, "Z speed is above the profile's cap")

    def _axis_speed(self, axis: str, words: dict, speed: float) -> float:
        """An axis runs at its share of the path; a move from an unknown start counts as all one axis."""
        if axis not in self.position:
            return speed
        travel = [words[name] - self.position[name] for name in "XYZ" if name in words and name in self.position]
        distance = math.hypot(*travel)
        return speed * abs(words[axis] - self.position[axis]) / distance if distance else 0.0

    def _z_speed(self, words: dict, speed: float) -> float:
        """A move's feed rate is shared by its axes, so Z runs at its share of the path."""
        previous_z = self.position.get("Z")
        if previous_z is None:
            return speed  # the first Z move has no known start, so assume all of it is Z
        travel = [words[axis] - self.position[axis] for axis in "XYZ" if axis in words and axis in self.position]
        distance = math.hypot(*travel)
        return speed * abs(words["Z"] - previous_z) / distance if distance else 0.0

    @staticmethod
    def _words(number: int, line: str):
        for word in line.split()[1:]:
            letter, value = word[0], word[1:]
            if letter == "E":
                _fail(number, line, "extrusion is not allowed")
            if letter not in "XYZF":
                _fail(number, line, "command is not allowed")
            yield letter, float(value)


def check_gcode(text: str, profile: MachineProfile, native: bool = False) -> None:
    """Raises SafetyError on the first line that is not known to be safe. native allows a tone block."""
    gate = _Gate(profile, native)
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.split(";", 1)[0].strip()
        if line:
            gate.check(number, line)
    if not gate.homed:
        raise SafetyError("the file never homes the printer")
    if gate.in_tones:
        raise SafetyError("the tone block never ends")
