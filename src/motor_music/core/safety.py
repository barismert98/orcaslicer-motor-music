"""The last gate before a file is written: an allow-list, so anything unexpected is refused.

A file is plain text with one line end: any character outside printable ASCII is refused, because
Python and a printer's firmware do not agree on what counts as a space, a digit or the end of a line.
A file uses one command set. A motion file has no tone command. A tone file has exactly one tone block
with a note in it, parks the head once before and once after it, and has no note moves and no Z homing,
so the motors never sing with the nozzle on the plate.
"""
from __future__ import annotations

import math
import re

from .errors import SafetyError
from .limits import HARD_MAX_SPEED, NO_START, START_GENERIC, MachineProfile

SECONDS_PER_MINUTE = 60.0
MILLISECONDS_PER_SECOND = 1000.0
NUMBER = re.compile(r"-?\d+(?:\.\d+)?$", re.ASCII)
CENTER_TOLERANCE = 0.01  # mm
COORDINATE_DECIMALS = 3  # a file is written to 0.001 mm
ROUNDING_ALLOWANCE = 1.01  # coordinates are written to 0.001 mm, which shifts an axis' share a little
BED_LOWER_LINE = "G380 S2 Z30 F300"
HOME_LINE = "G28 X"
Z_HOME_LINE = "G28 Z P0"
MOVES_BEFORE_Z_HOMING = 1  # the one that parks the head at the bed center
HEATER_LINES = ("M104 S0", "M140 S0")
GENERIC_HOME_LINE = "G28"
GENERIC_FIXED_LINES = {"G90", "M220 S100", "M400", "M104 S0", "M140 S0", GENERIC_HOME_LINE}
GENERIC_PATTERN_LINES = ()
GENERIC_PAUSE = re.compile(r"G4 P(\d+)$", re.ASCII)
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
PATTERN_LINES = (re.compile(r"M73 P\d+ R\d+$", re.ASCII),)
PAUSE = re.compile(r"M400 P(\d+)$", re.ASCII)
ACCELERATION = re.compile(r"M204 S(\d+(?:\.\d+)?)$", re.ASCII)
LINEAR_MOVE = re.compile(r"G1(?: |$)")
TONE_START, TONE_WAIT = "M1006 S1", "M1006 W"
TONE_MOTORS_ON, TONE_SETTLE = "M17", "M400 S1"  # M400 S1 waits one second, so it may not be repeated
LINE_BEFORE = {TONE_SETTLE: TONE_MOTORS_ON, TONE_START: TONE_SETTLE}  # the one order a tone block opens in
TONE_LINE = re.compile(r"M1006 A(\d+) B(\d+) L(\d+) C(\d+) D(\d+) M(\d+) E(\d+) F(\d+) N(\d+)$", re.ASCII)
TONE_NOTE_MAX, TONE_UNITS_MAX, TONE_LEVEL_MAX = 72, 200, 100
TONE_UNIT_MS = 10  # one duration unit of a tone line
PARK_BEFORE_TONES, PARK_AFTER_TONES = 0, 1  # how many tone blocks have started at each park move
REQUIRED_PARKS = {PARK_BEFORE_TONES, PARK_AFTER_TONES}
LINE_END = "\n"  # the only line end a file is written with
NOT_PLAIN_TEXT = re.compile(r"[^\x20-\x7e]")  # anything but printable ASCII
NOT_PLAIN_TEXT_REASON = "a character is not plain text, so a printer could read another number or command there"


def _fail(number: int, line: str, reason: str) -> None:
    raise SafetyError(f"line {number}: {line!r}: {reason}")


class _Gate:
    def __init__(self, profile: MachineProfile, native: bool = False) -> None:
        if profile.start_family == NO_START:
            raise SafetyError("no printer file can be made with this preset: it has no start that was checked on a printer")
        if native and profile.start_family == START_GENERIC:
            raise SafetyError("Bambu tones cannot follow the portable start: a file uses one command set")
        self.profile = profile
        self.acceleration: float | None = None
        self.paused_ms = 0
        self.nozzle_on_plate = False  # true from Z homing until the first lift
        self.native = native
        self.in_tones = False
        self.tone_blocks = 0
        self.tone_units = 0
        self.has_note = False  # true once a tone line makes a motor sound
        self.tone_motors_on = False
        self.previous_line = ""
        self.parked_after_blocks: set = set()  # how many tone blocks had started at each park move
        self.heaters_off: set = set()
        self.lowered = False
        self.homed = False
        self.z_homed = False
        self.relative = False
        self.moves = 0
        self.position: dict = {}
        self.generic = profile.start_family == START_GENERIC
        self.fixed_lines = GENERIC_FIXED_LINES if self.generic else FIXED_LINES
        self.pattern_lines = GENERIC_PATTERN_LINES if self.generic else PATTERN_LINES
        self.pause = GENERIC_PAUSE if self.generic else PAUSE

    def check(self, number: int, line: str) -> None:
        self._check_line(number, line)
        self.previous_line = line

    def check_end(self) -> None:
        """What only the whole file can show."""
        if not self.homed:
            raise SafetyError("the file never homes the printer")
        if self.in_tones:
            raise SafetyError("the tone block never ends")
        if self.native and not self.tone_blocks:
            raise SafetyError("a tone file needs one tone block, and this file has none")
        if self.native and self.parked_after_blocks != REQUIRED_PARKS:
            raise SafetyError("in a tone file the head must be parked before and after the tones")

    def _check_line(self, number: int, line: str) -> None:
        if self.native and self._check_tone(number, line):
            return
        if self.in_tones:
            _fail(number, line, "only tone lines may run while the built-in tones play, so the head stays still")
        if LINEAR_MOVE.match(line):
            self._check_move(number, line)
            return
        acceleration = ACCELERATION.match(line)
        pause = self.pause.match(line)
        if acceleration:
            self._set_acceleration(number, line, float(acceleration.group(1)))
        elif pause:
            self.paused_ms += int(pause.group(1))
            if self.paused_ms > self.profile.max_song_seconds * MILLISECONDS_PER_SECOND:
                _fail(number, line, "the pauses add up to more than the longest song")
        elif line in self.fixed_lines:
            self._track_state(number, line)
        elif not any(pattern.match(line) for pattern in self.pattern_lines):
            _fail(number, line, "command is not allowed")

    def _set_acceleration(self, number: int, line: str, value: float) -> None:
        if not 0 < value <= self.profile.acceleration:
            _fail(number, line, "acceleration is zero or above the profile's cap")
        self.acceleration = value

    def _check_tone(self, number: int, line: str) -> bool:
        """True when the line is part of the built-in tone block and is within Bambu's ranges."""
        if line == TONE_START:
            if self.tone_blocks or not self.homed:
                _fail(number, line, "the tone block starts once, after homing")
            self._check_tone_opening(number, line)
            if PARK_BEFORE_TONES not in self.parked_after_blocks:
                _fail(number, line, "in a tone file the head must be parked before the tones")
            self.in_tones = True
            self.tone_blocks += 1
            return True
        if line == TONE_WAIT:
            if not self.in_tones:
                _fail(number, line, "the tone block ends before it starts")
            if not self.has_note:
                _fail(number, line, "the tone block is empty: no motor plays a note in it")
            self.in_tones = False
            return True
        if line in (TONE_MOTORS_ON, TONE_SETTLE) and not self.in_tones:
            self._check_tone_opening(number, line)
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
        self.tone_units += max(units)
        if self.tone_units * TONE_UNIT_MS > self.profile.max_song_seconds * MILLISECONDS_PER_SECOND:
            _fail(number, line, "the tones add up to more than the longest song")
        self.has_note = self.has_note or any(note and level for note, level in zip(notes, levels))
        return True

    def _check_tone_opening(self, number: int, line: str) -> None:
        """M17 comes once, and M400 S1 and M1006 S1 each right after the line before them, so none can repeat."""
        if line == TONE_MOTORS_ON:
            if self.tone_motors_on:
                _fail(number, line, "the tone block's opening lines come once")
            self.tone_motors_on = True
        elif self.previous_line != LINE_BEFORE[line]:
            _fail(number, line, f"the tone block opens with {TONE_MOTORS_ON}, {TONE_SETTLE}, {TONE_START}, once and in that order")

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
            if self.homed:
                _fail(number, line, "the printer may be homed only once")
            self.homed = self.z_homed = self.nozzle_on_plate = True  # G28 on its own homes every axis, Z included
        elif line == Z_HOME_LINE:
            if self.native:
                _fail(number, line, "a tone file never homes Z: the motors sing in place, and not with the nozzle on the plate")
            if not self.profile.z_voice:
                _fail(number, line, "the nozzle may touch the plate only with the Bass lane on")
            if not self.homed:
                _fail(number, line, "Z may be homed only after X and Y")
            if self.z_homed:
                _fail(number, line, "Z may be homed only once")
            if self.moves > MOVES_BEFORE_Z_HOMING:
                _fail(number, line, "Z may be homed only before the music")
            if not self._at_center(self.position):
                _fail(number, line, "Z may be homed only at the bed center")
            self.z_homed = self.nozzle_on_plate = True

    def _at_center(self, position: dict) -> bool:
        center = {"X": self.profile.x_center, "Y": self.profile.y}
        return all(abs(position.get(axis, math.inf) - value) <= CENTER_TOLERANCE for axis, value in center.items())

    def _is_park_target(self, words: dict) -> bool:
        """Exactly the center as it is written in a file: any tolerance would leave room for small note moves."""
        center = {"X": self.profile.x_center, "Y": self.profile.y}
        return all(words.get(axis) == round(value, COORDINATE_DECIMALS) for axis, value in center.items())

    def _count_park(self, number: int, line: str) -> None:
        if self.tone_blocks in self.parked_after_blocks:
            _fail(number, line, "in a tone file the head is parked once before the tones and once after them")
        self.parked_after_blocks.add(self.tone_blocks)

    def _check_ready_to_home(self, number: int, line: str) -> None:
        if self.heaters_off != set(HEATER_LINES):
            _fail(number, line, "both heaters must be commanded off before homing")
        if not self.lowered:
            _fail(number, line, "the bed must be lowered before homing")
        if self.homed:
            _fail(number, line, "X and Y may be homed only once")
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
        if self.acceleration is None:
            _fail(number, line, "a move comes before the acceleration limit")
        if self.nozzle_on_plate and ("X" in words or "Y" in words):
            _fail(number, line, "the nozzle must lift off the plate before the head travels")
        if self.native and not self._is_park_target(words):
            _fail(number, line, "in a tone file the head may only be parked at the bed center")
        self._check_limits(number, line, words)
        if self.native:
            self._count_park(number, line)
        self.moves += 1
        self.position.update({axis: value for axis, value in words.items() if axis != "F"})
        if "Z" in words:
            self.nozzle_on_plate = False

    def _check_limits(self, number: int, line: str, words: dict) -> None:
        profile = self.profile
        speed = words["F"] / SECONDS_PER_MINUTE
        if speed <= 0:
            _fail(number, line, "speed must be above zero")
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
            if self._z_share(words, speed) > profile.z_max_speed:
                _fail(number, line, "Z speed is above the profile's cap")
            if self._z_share(words, self.acceleration) > profile.z_acceleration * ROUNDING_ALLOWANCE:
                _fail(number, line, "Z acceleration is above the profile's cap")

    def _axis_speed(self, axis: str, words: dict, speed: float) -> float:
        """An axis runs at its share of the path; a move from an unknown start counts as all one axis."""
        if axis not in self.position:
            return speed
        travel = [words[name] - self.position[name] for name in "XYZ" if name in words and name in self.position]
        distance = math.hypot(*travel)
        return speed * abs(words[axis] - self.position[axis]) / distance if distance else 0.0

    def _z_share(self, words: dict, speed: float) -> float:
        """Z's share of a path speed or a path acceleration: a move divides both among its axes."""
        previous_z = self.position.get("Z")
        if previous_z is None:
            return speed  # the first Z move has no known start, so assume all of it is Z
        travel = [words[axis] - self.position[axis] for axis in "XYZ" if axis in words and axis in self.position]
        distance = math.hypot(*travel)
        return speed * abs(words["Z"] - previous_z) / distance if distance else 0.0

    @staticmethod
    def _words(number: int, line: str):
        seen = set()
        for word in line.split()[1:]:
            letter, value = word[0], word[1:]
            if letter == "E":
                _fail(number, line, "extrusion is not allowed")
            if letter not in "XYZF":
                _fail(number, line, "command is not allowed")
            if letter in seen or not NUMBER.match(value):
                _fail(number, line, "an axis is repeated or is not a plain number")
            seen.add(letter)
            yield letter, float(value)


def check_gcode(text: str, profile: MachineProfile, native: bool = False) -> None:
    """Raises SafetyError on the first line that is not known to be safe. native requires one tone block."""
    gate = _Gate(profile, native)
    # Split at the one line end a file is written with: any other one stays in its line and is refused there.
    for number, raw in enumerate(text.split(LINE_END), start=1):
        if NOT_PLAIN_TEXT.search(raw):
            _fail(number, raw, NOT_PLAIN_TEXT_REASON)
        line = raw.split(";", 1)[0].strip()
        if line:
            gate.check(number, line)
    gate.check_end()
