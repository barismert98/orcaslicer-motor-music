"""Which printers the plugin will make files for.

The start sequence uses Bambu-specific commands and has only been run on an X1 Carbon, and the safe
box assumes its bed. Another printer needs its own start sequence and bounds before it is added here.
"""
from __future__ import annotations

from dataclasses import dataclass

from .errors import SafetyError
from .kinematics import motors_on_x_move
from .limits import X1C

X1_CARBON_MODEL_IDS = ("BL-P001", "3DPrinter-X1-Carbon")
X1_CARBON_PRESET = "Bambu Lab X1 Carbon"
X1_CARBON_LABEL = "Bambu Lab X1 Carbon (CoreXY)"
UNSUPPORTED_MESSAGE = "Motor Music only makes files for the Bambu Lab X1 Carbon so far."


@dataclass(frozen=True)
class PrinterStatus:
    supported: bool
    label: str
    motors: int


def _x1_carbon_status() -> PrinterStatus:
    return PrinterStatus(True, X1_CARBON_LABEL, len(motors_on_x_move(X1C.kinematics)))


def status_for(selected_model_id, preset_model) -> PrinterStatus:
    """A connected printer's model decides; the printer preset is used only when none is selected."""
    if selected_model_id:
        supported = selected_model_id in X1_CARBON_MODEL_IDS
    else:
        supported = preset_model == X1_CARBON_PRESET
    return _x1_carbon_status() if supported else PrinterStatus(False, UNSUPPORTED_MESSAGE, 0)


def require_supported(status: PrinterStatus) -> None:
    if not status.supported:
        raise SafetyError(UNSUPPORTED_MESSAGE)
