"""The printer the user plays on: its preset, its structure and its own tuning.

Plain functions over the plugin storage folder, so the plugin class only routes messages.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, replace

from .core import machines, printers, tuning
from .core.limits import FULL_STEPS_PER_MM_ESTIMATE, NO_START, START_BAMBU, MachineProfile

TUNING_FILE = "tuning_by_printer.json"  # kept per printer and structure, because step counts differ
UNNAMED_PRINTER = "Selected printer"
# Process settings that name a script or a plugin OrcaSlicer runs on finished G-code.
FINISHING_KEYS = ("post_process", "slicing_pipeline_plugin")
EMPTY_LIST_CHARACTERS = '"; '  # OrcaSlicer writes an empty list of texts as nothing, or as empty quotes


@dataclass(frozen=True)
class Choice:
    settings: machines.PrinterSettings
    structure: str
    profile: MachineProfile

    @property
    def key(self) -> str:
        return f"{self.settings.name or UNNAMED_PRINTER}|{self.structure}"

    @property
    def tested(self) -> bool:
        return machines.is_tested(self.settings, self.structure)

    @property
    def has_checked_start(self) -> bool:
        """False too for an X1 Carbon preset whose motion limits no profile could be built from."""
        return self.profile.start_family == START_BAMBU


def _read(storage: str, name: str) -> dict:
    try:
        with open(os.path.join(storage, name), encoding="utf-8") as handle:
            return json.load(handle)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}  # a damaged file must not lock the tab; the next change writes a good one


def _write(storage: str, name: str, data: dict) -> None:
    with open(os.path.join(storage, name), "w", encoding="utf-8") as handle:
        json.dump(data, handle)


def current(value_of) -> Choice:
    settings = machines.settings_from_preset(value_of)
    structure = machines.structure_from_preset(value_of)
    try:
        profile = machines.build_profile(settings, structure)
    except ValueError:
        profile = machines.listening_profile(structure)  # has no start, so no file can come from it
    return Choice(settings, structure, profile)


def released_profile(choice: Choice, steps: float) -> MachineProfile:
    """What a file may use: the two head motors at the test files' limits, and never the Z motor.

    Bass, Z tuning, built-in tones, other volumes and the portable start stay in core/ until each has run on a
    printer. Any preset but the X1 Carbon's therefore gets a profile without a start, which the gate refuses.
    """
    start = START_BAMBU if choice.has_checked_start else NO_START
    return replace(tuning.tuned_profile(choice.profile, steps), z_voice=False, start_family=start)


def _is_empty(value) -> bool:
    """value is a text from the running presets, or a text or a list of texts from a project file."""
    parts = value if isinstance(value, list) else [value]
    return not any(str(part).strip(EMPTY_LIST_CHARACTERS) for part in parts)


def finishing_problem(value_of) -> str:
    """Why finished G-code might be changed after the check, or an empty text.

    value_of returns None for a setting that could not be read. OrcaSlicer 2.5 has both settings in every full
    configuration, so None is a failed reading, never an empty setting.
    """
    values = [value_of(key) for key in FINISHING_KEYS]
    if any(value is None for value in values):
        return printers.FINISHING_UNKNOWN_MESSAGE
    return "" if all(map(_is_empty, values)) else printers.SCRIPTS_MESSAGE


def blocker(choice: Choice, device: str, finishing: str) -> str:
    """Why no printer file can be made right now, or an empty text."""
    if choice.settings.name != machines.TESTED_MODEL:
        return printers.UNSUPPORTED_MESSAGE
    if not choice.tested:
        return printers.ALTERED_MESSAGE.format(differences=", ".join(machines.differences_from_tested(choice.settings)))
    if not choice.has_checked_start:
        return printers.MOTION_LIMITS_MESSAGE
    if device == printers.DEVICE_OTHER:
        return printers.WRONG_PRINTER_MESSAGE
    return finishing


def read_steps(storage: str, key: str) -> float:
    return float(read_tuning(storage, key).get("full_steps_per_mm", FULL_STEPS_PER_MM_ESTIMATE))


def read_tuning(storage: str, key: str) -> dict:
    return _read(storage, TUNING_FILE).get(key, {})


def write_tuning(storage: str, key: str, state: dict) -> None:
    everything = _read(storage, TUNING_FILE)
    everything[key] = state
    _write(storage, TUNING_FILE, everything)
