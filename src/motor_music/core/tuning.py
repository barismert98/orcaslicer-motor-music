"""Calibrates pitch from a tuner reading, because step counts differ between machines."""
from __future__ import annotations

import math
from dataclasses import replace

from .limits import MachineProfile

REFERENCE_PITCH = 69  # A4
REFERENCE_HERTZ = 440.0
MIN_READING_HZ = 100.0
MAX_READING_HZ = 2000.0
# The narrowest and widest values that still leave A4 inside the planner's speed range.
MIN_STEPS_PER_MM = 3.0
MAX_STEPS_PER_MM = 20.0
# ESTIMATE: a 1.8 degree motor on an 8 mm lead screw. Used until the user tunes Z on a printer.
Z_STEPS_ESTIMATE = 25.0
Z_REFERENCE_SPEED = 10.0  # mm/s, safely under the Z cap on any machine
MIN_Z_READING_HZ = 40.0
MAX_Z_READING_HZ = 2000.0


def _check_steps(steps: float) -> None:
    if not MIN_STEPS_PER_MM <= steps <= MAX_STEPS_PER_MM:
        raise ValueError(f"full steps per mm must be {MIN_STEPS_PER_MM:g} to {MAX_STEPS_PER_MM:g}, got {steps:.2f}")


def corrected_steps(steps_used: float, measured_hz: float) -> float:
    """The tone was made assuming steps_used, so the true value scales with the measured pitch."""
    lowest = max(MIN_READING_HZ, math.ceil(MIN_STEPS_PER_MM * REFERENCE_HERTZ / steps_used))
    highest = min(MAX_READING_HZ, math.floor(MAX_STEPS_PER_MM * REFERENCE_HERTZ / steps_used))
    if not lowest <= measured_hz <= highest:
        raise ValueError(f"the reading of the tuning note must be {lowest:g} to {highest:g} Hz; check that the tuner hears only the printer")
    corrected = steps_used * measured_hz / REFERENCE_HERTZ
    _check_steps(corrected)
    return corrected


def z_steps_from_reading(measured_hz: float) -> float:
    """The Z tone runs at a fixed speed, so its pitch gives the Z motor's steps per mm directly."""
    if not MIN_Z_READING_HZ <= measured_hz <= MAX_Z_READING_HZ:
        raise ValueError(f"the Z tuner reading must be {MIN_Z_READING_HZ:g} to {MAX_Z_READING_HZ:g} Hz")
    return measured_hz / Z_REFERENCE_SPEED


def tuned_profile(base: MachineProfile, steps: float, z_steps: float | None = None) -> MachineProfile:
    _check_steps(steps)
    return replace(base, full_steps_per_mm=steps, z_steps_per_mm=z_steps)
