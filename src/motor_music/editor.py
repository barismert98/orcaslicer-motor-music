"""The note editor's side of the page messages. Plain functions, so the plugin class only routes."""
from __future__ import annotations

import base64
import os

from .core import score, song
from .core.limits import MachineProfile

SCORES_FOLDER = "scores"
MIDI_SUFFIX = ".mid"
UNFINISHED_SUFFIX = ".tmp"
BUILTIN_NAME = "First melody"


def limits_reply(profile: MachineProfile) -> dict:
    lanes = []
    for lane in score.lane_limits(profile):
        minimum = {str(pitch): seconds for pitch, seconds in lane["min_seconds"].items()}  # JSON keys are text
        lanes.append({**lane, "min_seconds": minimum})
    return {"type": "score_limits", "lanes": lanes, "ticks_per_beat": score.TICKS_PER_BEAT}


def check_reply(written: score.Score, profile: MachineProfile) -> dict:
    """Problems by note index."""
    result = score.check(written, profile)
    problems = [{"index": problem.index, "reason": problem.reason} for problem in result.problems]
    return {"type": "score_check", "problems": problems, "seconds": result.seconds}


def build(written: score.Score, title, profile: MachineProfile) -> song.Song:
    return song.build_score(written, title or "song", profile)


def playable_reply(data: dict, profile: MachineProfile) -> dict:
    """The song without the notes that cannot play, so an imported file never needs fixing note by note."""
    kept, removed = score.playable_part(score.from_dict(data["score"]), profile)
    return {"type": "score_playable", "score": score.to_dict(kept), "removed": removed}


def _scores_folder(storage: str) -> str:
    folder = os.path.join(storage, SCORES_FOLDER)
    os.makedirs(folder, exist_ok=True)
    return folder


def _score_path(storage: str, name: str) -> str:
    return os.path.join(_scores_folder(storage), score.clean_name(name) + MIDI_SUFFIX)


def saved_names(storage: str) -> list:
    files = os.listdir(_scores_folder(storage))
    return sorted(name[: -len(MIDI_SUFFIX)] for name in files if name.lower().endswith(MIDI_SUFFIX))


def _replace_file(path: str, content: bytes) -> None:
    """The old file stays whole until the new one is complete."""
    unfinished = path + UNFINISHED_SUFFIX
    with open(unfinished, "wb") as handle:
        handle.write(content)
    os.replace(unfinished, path)


def save_reply(storage: str, data: dict) -> dict:
    """Saves the song, or asks first when that would replace one the page has no permission to replace.

    On Windows, March and march are the same file, so names are compared without case. The page's own mark for the
    song goes back with the answer, because the song on the screen can have changed by then.
    """
    written = score.from_dict(data["score"])
    if not written.notes:
        raise ValueError("the song has no notes yet")  # Open could not read such a file
    name = score.clean_name(data.get("name", ""))
    taken = next((saved for saved in saved_names(storage) if saved.casefold() == name.casefold()), None)
    if taken is not None and taken not in data.get("may_replace", ()):
        return {"type": "score_exists", "name": taken, "song": data.get("song")}
    name = taken or name
    path = _score_path(storage, name)
    _replace_file(path, score.to_midi(written))
    return {"type": "score_saved", "name": name, "path": path, "saved": saved_names(storage), "song": data.get("song")}


def list_reply(storage: str) -> dict:
    return {"type": "score_list", "saved": saved_names(storage)}


def _loaded(name: str, imported: score.Imported, saved: bool = False) -> dict:
    return {
        "type": "score_loaded",
        "name": name,
        "saved": saved,
        "score": score.to_dict(imported.score),
        "transpose": imported.transpose,
        "folded": imported.folded,
    }


def load_reply(storage: str, data: dict, profile: MachineProfile) -> dict:
    with open(_score_path(storage, data.get("name", "")), "rb") as handle:
        content = handle.read()
    return _loaded(data["name"], score.from_midi(content, profile), saved=True)


def import_reply(data: dict, profile: MachineProfile) -> dict:
    if data.get("builtin"):
        return _loaded(BUILTIN_NAME, score.Imported(song.first_melody(), 0, 0))
    content = base64.b64decode(data["data"], validate=True)
    return _loaded(score.suggested_name(data.get("name") or ""), score.from_midi(content, profile))
