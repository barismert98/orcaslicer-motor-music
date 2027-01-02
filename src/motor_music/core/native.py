"""Bambu built-in tones: M1006 makes the motors sing in place, louder and without the reversal dips.

Format, as Bambu's own start G-code and editor use it: `M1006 S1` starts the sequencer, each
`M1006 A B L C D M E F N` line is one time step for the X, Y and Z motors (note, duration, volume
per motor), and `M1006 W` waits for the tune to finish. A note value is the MIDI pitch minus 23,
0 is silence, durations are in 10 ms units of at most 200, and volumes run from 0 to 100.
Lanes map to motors: melody to X, middle to Y, bass to Z.
"""
from __future__ import annotations

from . import gcode, safety
from .errors import SafetyError
from .limits import MachineProfile
from .score import LANE_COUNT, LANE_NAMES, CheckResult, Problem, Score, overlapping

# (printer_model as OrcaSlicer names it, firmware version as the printer shows it) for every printer on which
# a tone file has been heard. The X1 Carbon refused two of them with error 0500-4002 and no other model was
# tried, so the list is empty and the mode is off everywhere. Add a pair only with a dated record of the run.
VERIFIED_ROUTES: frozenset = frozenset()
VERIFIED_MODELS: frozenset = frozenset(model for model, _firmware in VERIFIED_ROUTES)
UNVERIFIED_ROUTE = (
    "built-in tones are off for {printer}: no tone file has played on this printer model with this firmware, "
    "and the X1 Carbon refused both that were tried"
)
UNKNOWN_PRINTER, UNKNOWN_FIRMWARE = "an unnamed printer", "unknown firmware"
# Written into every tone file, so a file that leaves the tests by hand still says what it is.
UNTRIED_COMMENT = "; Untried: built-in tones have not played on any printer. Not for use outside a recorded test."

FIRST_PITCH = 24  # note value 1
LAST_PITCH = 95  # note value 72, the top of Bambu's volume table
PITCH_OFFSET = 23
UNIT_SECONDS = 0.01
MAX_UNITS = 200
MIN_UNITS = 2  # one unit can round away to nothing
MIN_SECONDS = MIN_UNITS * UNIT_SECONDS
QUIET_LEVEL, MIDDLE_LEVEL, LOUD_LEVEL = 20, 60, 100  # tone volume at slider 0, 50 and 100
DEFAULT_VOLUME, MAX_VOLUME = 50, 100
TONE_START, TONE_WAIT = "M1006 S1", "M1006 W"


def lane_limits() -> list:
    minimum = {pitch: MIN_SECONDS for pitch in range(FIRST_PITCH, LAST_PITCH + 1)}
    return [
        {"lane": lane, "available": True, "low": FIRST_PITCH, "high": LAST_PITCH, "min_seconds": dict(minimum)}
        for lane in range(LANE_COUNT)
    ]


def check(written: Score, profile: MachineProfile) -> CheckResult:
    problems = [Problem(index, "notes in one lane cannot overlap") for index in sorted(overlapping(written))]
    for index, note in enumerate(written.notes):
        if not FIRST_PITCH <= note.pitch <= LAST_PITCH:
            problems.append(Problem(index, f"this pitch is outside the built-in tone range for the {LANE_NAMES[note.lane]} lane"))
        elif written.seconds(note.length) < MIN_SECONDS:
            problems.append(Problem(index, "this note is too short for the 10 ms tone timing"))
    seconds = written.seconds(max((note.end for note in written.notes), default=0))
    if seconds > profile.max_song_seconds:
        problems.append(Problem(None, f"the song is {seconds:.0f} s long; the limit is {profile.max_song_seconds:.0f} s"))
    return CheckResult(problems, seconds)


def tone_level(volume: int) -> int:
    if volume <= DEFAULT_VOLUME:
        return round(QUIET_LEVEL + (MIDDLE_LEVEL - QUIET_LEVEL) * volume / DEFAULT_VOLUME)
    return round(MIDDLE_LEVEL + (LOUD_LEVEL - MIDDLE_LEVEL) * (volume - DEFAULT_VOLUME) / (MAX_VOLUME - DEFAULT_VOLUME))


def _units(written: Score, tick: int) -> int:
    """Absolute rounding, so error never builds up from one step to the next."""
    return round(written.seconds(tick) / UNIT_SECONDS)


def _steps(written: Score) -> list:
    """(units, note value per lane) for every span between note edges, rests included."""
    edges = sorted({0, *(tick for note in written.notes for tick in (note.start, note.end))})
    steps = []
    for start, end in zip(edges, edges[1:]):
        values = [0] * LANE_COUNT
        for note in written.notes:
            if note.start <= start < note.end:
                values[note.lane] = note.pitch - PITCH_OFFSET
        units = _units(written, end) - _units(written, start)
        if units > 0:
            steps.append((units, values))
    return steps


def tone_lines(written: Score, volume: int) -> list:
    level = tone_level(volume)
    lines = []
    for units, (x, y, z) in _steps(written):
        while units > 0:
            step = min(units, MAX_UNITS)
            lines.append(f"M1006 A{x} B{step} L{level} C{y} D{step} M{level} E{z} F{step} N{level}")
            units -= step
    return lines


def is_verified_route(printer_model: str | None, firmware: str | None) -> bool:
    """Whether a tone file has been heard on this model with this firmware. An unknown one never counts."""
    return bool(printer_model) and bool(firmware) and (printer_model, firmware) in VERIFIED_ROUTES


def require_verified_route(printer_model: str | None, firmware: str | None) -> None:
    if not is_verified_route(printer_model, firmware):
        printer = f"{printer_model or UNKNOWN_PRINTER} ({firmware or UNKNOWN_FIRMWARE})"
        raise SafetyError(UNVERIFIED_ROUTE.format(printer=printer))


def build_for_printer(written: Score, title: str, profile: MachineProfile, volume: int,
                      printer_model: str | None, firmware: str | None) -> tuple:
    """The only way a tone file may reach a user: refused unless this model and firmware have played one."""
    require_verified_route(printer_model, firmware)
    return build(written, title, profile, volume)


def build(written: Score, title: str, profile: MachineProfile, volume: int) -> tuple:
    """A file that homes and parks with Bambu's start, then plays the tune standing still.

    For tests and recorded printer runs only: it does not ask whether the printer was verified.
    The plugin goes through build_for_printer."""
    result = check(written, profile)
    if result.problems:
        raise SafetyError(result.problems[0].reason)
    if not written.notes:
        raise SafetyError("the song has no notes to play")
    title_line, *start = gcode.start_lines(profile, 1, title)
    lines = [
        title_line,
        UNTRIED_COMMENT,
        *start,
        safety.TONE_MOTORS_ON,
        safety.TONE_SETTLE,
        TONE_START,
        *tone_lines(written, volume),
        TONE_WAIT,
        "M400",
        *gcode.end_lines(profile),
    ]
    text = "\n".join(lines) + "\n"
    safety.check_gcode(text, profile, native=True)
    return text, gcode.STARTUP_SECONDS_ESTIMATE + result.seconds
