"""What must survive opening a song: the user's settings, and a project with unsaved changes.

Opening a song file closes the open project and loads the file's settings over the user's own. So
OrcaSlicer first writes a copy of the project, unsaved changes included. The song takes its settings from
that copy, and the copy is kept when it holds work the user has not saved. A kept copy is never deleted here:
it can be the only place that holds the work.
"""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass

from . import machine_state
from .core import package
from .core.errors import SafetyError

COPIES_FOLDER = "project copies"
COPY_PREFIX = "Project copy "
COPY_TIME_FORMAT = "%Y-%m-%d %H-%M-%S"
PROJECT_SUFFIX = ".3mf"
EXPORT_FAILED_MESSAGE = (
    "OrcaSlicer could not write a copy of your project and its settings, so nothing was opened. "
    "Open Prepare once, then try again."
)


@dataclass(frozen=True)
class Kept:
    settings: dict  # members for package.gcode_3mf
    copy_path: str  # where the unsaved project was copied, or empty


def model_on_plate(plater) -> bool:
    return plater.model().object_count() > 0


def _unused_path(folder: str) -> str:
    stem = os.path.join(folder, COPY_PREFIX + time.strftime(COPY_TIME_FORMAT))
    path, number = stem + PROJECT_SUFFIX, 2
    while os.path.exists(path):
        path, number = f"{stem} ({number}){PROJECT_SUFFIX}", number + 1
    return path


def _has_unsaved_work(plater) -> bool:
    return model_on_plate(plater) and (plater.is_project_dirty() or plater.is_presets_dirty())


def _checked_settings(path: str) -> dict:
    """These settings are the ones that go into the song file, so they are checked themselves."""
    settings = package.settings_from_project(path)
    problem = machine_state.finishing_problem(json.loads(settings[package.PROJECT_SETTINGS_MEMBER]).get)
    if problem:
        raise SafetyError(problem)
    return settings


def keep(plater, storage: str) -> Kept:
    """Reads the user's settings from OrcaSlicer's own copy of the project. Needs OrcaSlicer's UI thread."""
    folder = os.path.join(storage, COPIES_FOLDER)
    os.makedirs(folder, exist_ok=True)
    path = _unused_path(folder)
    stays = False
    try:
        unsaved = _has_unsaved_work(plater)
        plater.export_3mf_copy(path)
        settings = _checked_settings(path)
        stays = unsaved
    except (RuntimeError, OSError) as error:
        raise SafetyError(EXPORT_FAILED_MESSAGE) from error
    finally:  # after an error nothing opens, so the project itself is still there
        if not stays and os.path.exists(path):
            os.remove(path)
    return Kept(settings, path if stays else "")
