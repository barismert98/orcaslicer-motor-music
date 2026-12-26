"""The printer the user plays on: its preset, the chosen structure and its own tuning.

Plain functions over the plugin storage folder, so the plugin class only routes messages.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass

from .core import kinematics, machines
from .core.limits import MachineProfile

MACHINE_FILE = "machine.json"
TUNING_FILE = "tuning_by_printer.json"  # kept per printer and structure, because step counts differ
STRUCTURE_LABELS = (
    ("corexy", "CoreXY (X1 Carbon, P1, Voron)"),
    ("cartesian", "Cartesian, bed moves on Y (Ender, Prusa MK, A1)"),
    ("corexz", "CoreXZ (Voron Switchwire)"),
)
UNNAMED_PRINTER = "Selected printer"
BAMBU_PREFIX = "Bambu Lab"
SOUND_MOTION, SOUND_NATIVE = "motion", "native"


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


def _read(storage: str, name: str) -> dict:
    try:
        with open(os.path.join(storage, name), encoding="utf-8") as handle:
            return json.load(handle)
    except FileNotFoundError:
        return {}


def _write(storage: str, name: str, data: dict) -> None:
    with open(os.path.join(storage, name), "w", encoding="utf-8") as handle:
        json.dump(data, handle)


def current(storage: str, value_of) -> Choice:
    settings = machines.settings_from_preset(value_of)
    chosen = _read(storage, MACHINE_FILE).get(settings.name or UNNAMED_PRINTER)
    structure = chosen if chosen in machines.STRUCTURES else machines.structure_from_preset(value_of)
    return Choice(settings, structure, machines.build_profile(settings, structure))


def set_structure(storage: str, value_of, structure: str) -> Choice:
    if structure not in machines.STRUCTURES:
        raise ValueError("structure must be corexy, cartesian or corexz")
    settings = machines.settings_from_preset(value_of)
    choices = _read(storage, MACHINE_FILE)
    choices[settings.name or UNNAMED_PRINTER] = structure
    _write(storage, MACHINE_FILE, choices)
    return current(storage, value_of)


def read_tuning(storage: str, key: str) -> dict:
    return _read(storage, TUNING_FILE).get(key, {})


def write_tuning(storage: str, key: str, state: dict) -> None:
    everything = _read(storage, TUNING_FILE)
    everything[key] = state
    _write(storage, TUNING_FILE, everything)


def volume(storage: str, choice: Choice) -> int:
    stored = read_tuning(storage, choice.key).get("volume", machines.DEFAULT_VOLUME)
    try:
        return machines.check_volume(stored)
    except ValueError:
        return machines.DEFAULT_VOLUME


def set_volume(storage: str, choice: Choice, value) -> None:
    write_tuning(storage, choice.key, {**read_tuning(storage, choice.key), "volume": machines.check_volume(value)})


def native_available(choice: Choice) -> bool:
    """Built-in M1006 tones exist only in Bambu firmware."""
    return choice.settings.name.startswith(BAMBU_PREFIX)


def sound(storage: str, choice: Choice) -> str:
    stored = read_tuning(storage, choice.key).get("sound", SOUND_MOTION)
    return SOUND_NATIVE if stored == SOUND_NATIVE and native_available(choice) else SOUND_MOTION


def set_sound(storage: str, choice: Choice, mode) -> None:
    if mode not in (SOUND_MOTION, SOUND_NATIVE):
        raise ValueError("sound mode must be motion or native")
    if mode == SOUND_NATIVE and not native_available(choice):
        raise ValueError("built-in tones are only for Bambu Lab printers")
    write_tuning(storage, choice.key, {**read_tuning(storage, choice.key), "sound": mode})


def describe(choice: Choice) -> dict:
    """What the Tab's printer card shows."""
    profile = choice.profile
    return {
        "label": choice.settings.name or UNNAMED_PRINTER,
        "structure": choice.structure,
        "structures": [{"value": value, "label": label} for value, label in STRUCTURE_LABELS],
        "tested": choice.tested,
        "bed": [profile.bed_width, profile.bed_depth, profile.bed_height],
        "start": profile.start_family,
        "motors": len(kinematics.motors_on_x_move(profile.kinematics)),
        "z_voice": profile.z_voice,
        "native_available": native_available(choice),
        "supported": True,
    }
