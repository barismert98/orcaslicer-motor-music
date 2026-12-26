"""The note editor's side of the page messages. Plain functions, so the plugin class only routes."""
from __future__ import annotations

import base64
import os

from .core import native, score, song
from .core.limits import MachineProfile

SCORES_FOLDER = "scores"
MIDI_SUFFIX = ".mid"
BUILTIN_NAME = "Built-in test song"


def limits_reply(profile: MachineProfile, z_estimated: bool = False, tones: bool = False) -> dict:
    lanes = []
    for lane in native.lane_limits() if tones else score.lane_limits(profile):
        minimum = {str(pitch): seconds for pitch, seconds in lane["min_seconds"].items()}  # JSON keys are text
        estimated = lane["lane"] == score.BASS and lane["available"] and z_estimated and not tones
        lanes.append({**lane, "min_seconds": minimum, "estimated": estimated})
    return {"type": "score_limits", "lanes": lanes, "ticks_per_beat": score.TICKS_PER_BEAT}


def check_reply(data: dict, profile: MachineProfile, tones: bool = False) -> dict:
    written = score.from_dict(data["score"])
    result = native.check(written, profile) if tones else score.check(written, profile)
    problems = [{"index": problem.index, "reason": problem.reason} for problem in result.problems]
    return {"type": "score_check", "problems": problems, "seconds": result.seconds}


def build(data: dict, profile: MachineProfile, target_octaves: int = 0) -> tuple:
    """Returns the song and how many octaves the volume setting moved it (negative is down)."""
    written, octaves = score.shift_octaves(score.from_dict(data["score"]), profile, target_octaves)
    return song.build_score(written, data.get("title") or "song", profile), octaves


def _scores_folder(storage: str) -> str:
    folder = os.path.join(storage, SCORES_FOLDER)
    os.makedirs(folder, exist_ok=True)
    return folder


def _score_path(storage: str, name: str) -> str:
    return os.path.join(_scores_folder(storage), score.clean_name(name) + MIDI_SUFFIX)


def saved_names(storage: str) -> list:
    files = os.listdir(_scores_folder(storage))
    return sorted(name[: -len(MIDI_SUFFIX)] for name in files if name.endswith(MIDI_SUFFIX))


def save_reply(storage: str, data: dict) -> dict:
    written = score.from_dict(data["score"])
    path = _score_path(storage, data.get("name", ""))
    with open(path, "wb") as handle:
        handle.write(score.to_midi(written))
    return {"type": "score_saved", "name": data["name"], "path": path, "saved": saved_names(storage)}


def list_reply(storage: str) -> dict:
    return {"type": "score_list", "saved": saved_names(storage)}


def _loaded(name: str, imported: score.Imported) -> dict:
    return {
        "type": "score_loaded",
        "name": name,
        "score": score.to_dict(imported.score),
        "transpose": imported.transpose,
        "folded": imported.folded,
    }


def build_tones(data: dict, profile: MachineProfile, volume: int) -> tuple:
    """The built-in tone file (text, seconds) for the score."""
    return native.build(score.from_dict(data["score"]), data.get("title") or "song", profile, volume)


def load_reply(storage: str, data: dict, profile: MachineProfile, tones: bool = False) -> dict:
    with open(_score_path(storage, data.get("name", "")), "rb") as handle:
        content = handle.read()
    return _loaded(data["name"], score.from_midi(content, profile, native=tones))


def import_reply(data: dict, profile: MachineProfile, tones: bool = False) -> dict:
    if data.get("builtin"):
        return _loaded(BUILTIN_NAME, score.from_midi(song.builtin_test_midi(), profile, native=tones))
    content = base64.b64decode(data["data"], validate=True)
    return _loaded(data.get("name") or "imported", score.from_midi(content, profile, native=tones))
