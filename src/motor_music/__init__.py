"""Motor Music for OrcaSlicer 2.5: plays a MIDI file on the printer's motors."""
import binascii
import os
import re
import time
from dataclasses import dataclass

import orca

from . import editor, handover, machine_state, plate
from .core import package, printers, safety, score, song, tuning
from .core.errors import SafetyError
from .core.limits import FULL_STEPS_PER_MM_ESTIMATE, MachineProfile
from .core.midi import MidiError
from .ui import PAGE_HTML

SONG_FILE, TUNING_FILE = "motor_music_song", "motor_music_tuning"
PRINTER_FILE_SUFFIX = ".gcode.3mf"
# Each job has its own file name, because OrcaSlicer's window title shows it: with one name for all, a song that
# did not open would look like the one opened before it. The time keeps names apart after the plugin is reloaded.
JOB_TIME_FORMAT = "%H%M%S"
# Printer files of this version and, without a number, of earlier ones. OrcaSlicer's list of recent files can still
# point at them, and opening one there skips every check, so only the newest stays, and none after a restart.
OWN_PRINTER_FILE = re.compile(r"motor_music_(editor|tuning|z_tuning|song)(_\d+_\d+)?\.gcode\.3mf")
OPEN_IN_ORCASLICER, WRITE_ONLY = "open", "write"
UNKNOWN_VERSION = "2.5.5"  # written in the printer file when the running OrcaSlicer does not state its version
EXPECTED_ERRORS = (MidiError, SafetyError, ValueError, OSError, KeyError, TypeError, binascii.Error)


def storage():
    return orca.host.plugin.storage()


def preset_value(key):
    try:
        return orca.host.preset_bundle().full_config_value(key)
    except (RuntimeError, KeyError):
        return None


def running_version():
    try:
        return str(orca.host.app_info()["version"] or "").strip() or UNKNOWN_VERSION
    except (RuntimeError, KeyError, AttributeError, TypeError):
        return UNKNOWN_VERSION


def machine():
    return machine_state.current(preset_value)


def drop_old_printer_files(keep=""):
    for name in os.listdir(storage()):
        if OWN_PRINTER_FILE.fullmatch(name) and name != keep:
            os.remove(os.path.join(storage(), name))


def current_steps():
    return machine_state.read_steps(storage(), machine().key)


def current_profile():
    return machine_state.released_profile(machine(), current_steps())


def plater():
    try:
        return orca.host.plater()
    except RuntimeError as error:
        raise SafetyError(handover.EXPORT_FAILED_MESSAGE) from error


def device():
    """What OrcaSlicer says about the printer on the Device tab. It often says nothing."""
    try:
        selected = orca.host.selected_printer()
    except RuntimeError:
        selected = None
    return printers.device_kind(selected.get("model_id") if selected else None)


def blocker():
    return machine_state.blocker(machine(), device(), machine_state.finishing_problem(preset_value))


def refuse_when_blocked():
    reason = blocker()
    if reason:
        raise SafetyError(reason)


@dataclass(frozen=True)
class Job:
    """The one checked song that may be opened, and what it was made with."""

    number: int
    name: str  # the printer file without its suffix, as the window title begins
    gcode: str
    seconds: float
    profile: MachineProfile
    setup: tuple


class MotorMusicPage(orca.pages.PagesPluginCapabilityBase):
    def __init__(self):
        super().__init__()
        self._job = None
        self._jobs_made = 0
        self._score = None  # the notes the page shows, as last checked
        self._started = False

    def get_name(self):
        return "Motor Music"

    def get_ui(self):
        return PAGE_HTML

    def get_icon(self):
        """OrcaSlicer strips the extension, adds .svg and uses an existing path as it is."""
        return os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon.svg").replace("\\", "/")

    def on_message(self, data):
        handlers = {
            "init": self._init,
            "tuning_file": self._tuning_file,
            "tuning_apply": self._tuning_apply,
            "tuning_reset": self._tuning_reset,
            "score_limits": lambda _data: self.post_message(editor.limits_reply(current_profile())),
            "score_check": self._score_check,
            "score_build": self._score_build,
            "score_playable": lambda data: self.post_message(editor.playable_reply(data, current_profile())),
            "hand_over": self._hand_over,
            "score_save": lambda data: self.post_message(editor.save_reply(storage(), data)),
            "score_list": lambda _data: self.post_message(editor.list_reply(storage())),
            "score_load": lambda data: self.post_message(editor.load_reply(storage(), data, current_profile())),
            "score_import": lambda data: self.post_message(editor.import_reply(data, current_profile())),
        }
        handler = handlers.get(data.get("cmd"))
        if handler is None:
            return
        try:
            handler(data)
        except EXPECTED_ERRORS as error:
            self.post_message({"type": "error", "command": data["cmd"], "message": str(error)})

    def _init(self, _data):
        self._start_once()
        choice = machine()
        self.post_message({
            "type": "init",
            "printer": choice.settings.name or machine_state.UNNAMED_PRINTER,
            "blocker": blocker(),
            "device": device(),
            "setup": repr(self._setup()),
            "steps": current_steps(),
            "model_on_plate": self._model_on_plate(),
        })

    def _start_once(self):
        if self._started:
            return
        self._started = True
        try:
            drop_old_printer_files()
        except OSError as error:  # still open somewhere: say so, and let the tab start
            self.post_message({"type": "error", "message": f"An old printer file could not be removed: {error}"})

    @staticmethod
    def _model_on_plate():
        """None while OrcaSlicer has no plate to look at."""
        try:
            return handover.model_on_plate(orca.host.plater())
        except RuntimeError:
            return None

    # --- One checked song at a time ---

    @staticmethod
    def _setup():
        """Everything outside the notes that decides a file's moves. A change makes the file stale."""
        return (machine(), current_steps())

    def _make_job(self, kind, built, profile):
        safety.check_gcode(built.gcode, profile)
        self._jobs_made += 1
        name = f"{kind}_{time.strftime(JOB_TIME_FORMAT)}_{self._jobs_made}"
        self._job = Job(self._jobs_made, name, built.gcode, built.seconds, profile, self._setup())
        return {"job": self._job.number, "file": name}

    def _score_check(self, data):
        written = score.from_dict(data["score"])
        if written != self._score:
            self._job = None
        self._score = written
        self.post_message(editor.check_reply(written, current_profile()))

    def _score_build(self, data):
        refuse_when_blocked()
        written, profile = score.from_dict(data["score"]), current_profile()
        built = editor.build(written, data.get("title"), profile)
        self._score = written
        self.post_message({
            "type": "job_made",
            **self._make_job(SONG_FILE, built, profile),
            "seconds": built.seconds,
            "music_seconds": built.music_seconds,
        })

    def _checked_job(self, data):
        if self._job is None or data.get("job") != self._job.number:
            raise ValueError("make the printer file again before opening it")
        if data.get("plate_empty") is not True:
            raise ValueError("confirm that the build plate is empty first")
        if self._job.setup != self._setup():
            self._job = None
            raise ValueError("the printer preset or the tuning changed; make the printer file again")
        refuse_when_blocked()
        return self._job

    def _hand_over(self, data):
        """Writes the file only now, so it carries the settings the user has at this moment."""
        if data.get("how") not in (OPEN_IN_ORCASLICER, WRITE_ONLY):
            raise ValueError("unknown way to open the file")
        job = self._checked_job(data)
        kept = handover.keep(plater(), storage())
        content = package.checked_gcode_3mf(job.gcode, job.seconds, job.profile, running_version(), kept.settings)
        path = os.path.join(storage(), job.name + PRINTER_FILE_SUFFIX)
        self._drop_earlier_songs(os.path.basename(path))
        with open(path, "wb") as handle:
            handle.write(content)
        asked = data["how"] == OPEN_IN_ORCASLICER and plate.open_in_orca(path)
        self.post_message({"type": "handed_over", "how": data["how"], "asked": asked, "path": path, "copy": kept.copy_path})

    @staticmethod
    def _drop_earlier_songs(keep):
        try:
            drop_old_printer_files(keep)
        except OSError:
            pass  # OrcaSlicer may still hold an earlier song open; the next start removes it, or says why not

    # --- Pitch ---

    @staticmethod
    def _tuning():
        return machine_state.read_tuning(storage(), machine().key)

    @staticmethod
    def _write_tuning(state):
        machine_state.write_tuning(storage(), machine().key, state)

    def _tuning_file(self, _data):
        refuse_when_blocked()
        steps, profile = current_steps(), current_profile()
        built = song.build_tuning_tone(profile)
        self._write_tuning({**self._tuning(), "reference_steps_per_mm": steps})
        self.post_message({
            "type": "tuning_file",
            **self._make_job(TUNING_FILE, built, profile),
            "expected_hz": tuning.REFERENCE_HERTZ,
            "seconds": built.seconds,
        })

    def _tuning_apply(self, data):
        state = self._tuning()
        steps_used = float(state.get("reference_steps_per_mm", current_steps()))
        steps = tuning.corrected_steps(steps_used, float(data["hz"]))
        self._write_tuning({**state, "full_steps_per_mm": steps})
        self.post_message({"type": "tuning", "steps": steps})

    def _tuning_reset(self, _data):
        state = {key: value for key, value in self._tuning().items() if key not in ("full_steps_per_mm", "reference_steps_per_mm")}
        self._write_tuning(state)
        self.post_message({"type": "tuning", "steps": FULL_STEPS_PER_MM_ESTIMATE})


@orca.plugin
class MotorMusicPlugin(orca.base):
    def register_capabilities(self):
        orca.register_capability(MotorMusicPage)
