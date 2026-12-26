"""How head motion maps to motors on each common machine layout.

A move along X sounds the same pitch on all three layouts, because the motors involved run at
the head's speed. The layouts differ in how many motors sound and in what a second voice needs.
"""
from __future__ import annotations

from enum import Enum


class Kinematics(Enum):
    COREXY = "corexy"
    CARTESIAN = "cartesian"
    COREXZ = "corexz"


def motor_speeds(layout: Kinematics, vx: float, vy: float, vz: float) -> dict:
    """Belt or screw speed of each motor, in mm/s, for a given head velocity."""
    if layout is Kinematics.COREXY:
        return {"A": vx + vy, "B": vx - vy, "Z": vz}
    if layout is Kinematics.COREXZ:
        return {"A": vx + vz, "B": vx - vz, "Y": vy}
    return {"X": vx, "Y": vy, "Z": vz}


def axis_velocity(layout: Kinematics, first: float, second: float, third: float) -> tuple:
    """Head velocity (vx, vy, vz) that runs the music motors at these signed speeds.

    CoreXY: the first two voices are motors A and B. Cartesian: X and Y (the bed). CoreXZ: X, where
    both motors move together, and Y. The third voice is the Z axis.
    """
    if layout is Kinematics.COREXY:
        return ((first + second) / 2, (first - second) / 2, third)
    return (first, second, third)


def lone_partner_speed(layout: Kinematics, first: float) -> float:
    """With only one X/Y voice, CoreXY doubles it on motor B; the other layouts leave Y still."""
    return first if layout is Kinematics.COREXY else 0.0


def motors_on_x_move(layout: Kinematics) -> tuple:
    """Names of the motors that run during a pure X move."""
    return tuple(name for name, speed in motor_speeds(layout, 1.0, 0.0, 0.0).items() if speed)
