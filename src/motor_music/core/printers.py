"""Which printer the plugin makes files for, and what it says when that is not the one selected.

The start sequence uses Bambu commands and has only run on an X1 Carbon. Another printer needs its own
start and bounds, tried on it, first.
"""
from __future__ import annotations

X1_CARBON_MODEL_IDS = ("BL-P001", "3DPrinter-X1-Carbon")
DEVICE_X1_CARBON, DEVICE_OTHER, DEVICE_UNKNOWN = "x1c", "other", "unknown"

UNSUPPORTED_MESSAGE = (
    "Motor Music makes printer files only for the Bambu Lab X1 Carbon with a 0.4 mm nozzle. "
    "You can still write and listen. To make a file, select that preset in Prepare, then come back."
)
ALTERED_MESSAGE = (
    "This preset differs from the supported X1 Carbon: {differences}. "
    "Select the original Bambu Lab X1 Carbon 0.4 nozzle preset in Prepare."
)
WRONG_PRINTER_MESSAGE = "The printer selected in OrcaSlicer is not an X1 Carbon. Select your X1 Carbon on the Device tab."
MOTION_LIMITS_MESSAGE = (
    "This preset has motion limits Motor Music cannot use. "
    "Select the original Bambu Lab X1 Carbon 0.4 nozzle preset in Prepare. You can still write and listen."
)
FINISHING_UNKNOWN_MESSAGE = (
    "Motor Music could not check whether your process preset changes finished G-code, so it makes no printer file. "
    "Select another process preset in Prepare, then come back."
)
SCRIPTS_MESSAGE = (
    "Your process preset runs a script or a plugin on finished G-code, and nobody has tried what that does to a song. "
    "Select a process preset without it in Prepare."
)


def device_kind(model_id) -> str:
    """model_id is what OrcaSlicer reports for the printer on the Device tab, or None."""
    if not model_id:
        return DEVICE_UNKNOWN
    return DEVICE_X1_CARBON if model_id in X1_CARBON_MODEL_IDS else DEVICE_OTHER
