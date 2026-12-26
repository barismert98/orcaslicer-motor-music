"""Motor Music for OrcaSlicer 2.5: plays a MIDI file on the printer's motors."""
import base64
import binascii
import os

import orca

from . import editor, machine_state, plate
from .core import machines, package, printers, song, tuning
from .core.errors import SafetyError
from .core.limits import FULL_STEPS_PER_MM_ESTIMATE
from .core.midi import MidiError
from .ui import PAGE_HTML

SONG_FILE = "motor_music_song.gcode.3mf"
TUNING_FILE = "motor_music_tuning.gcode.3mf"
Z_TUNING_FILE = "motor_music_z_tuning.gcode.3mf"
EDITOR_FILE = "motor_music_editor.gcode.3mf"
PRINTER_FILE_SUFFIX = ".gcode.3mf"
MAX_ROLL_NOTES = 4000  # enough to draw a whole song without an oversized page message
DEFAULT_TITLE = "song"
DEFAULT_VOICES = 1
EXPECTED_ERRORS = (MidiError, SafetyError, ValueError, OSError, KeyError, TypeError, binascii.Error)


def storage_path(name):
    return os.path.join(orca.host.plugin.storage(), name)


def preset_value(key):
    try:
        return orca.host.preset_bundle().full_config_value(key)
    except (RuntimeError, KeyError):
        return None


def machine():
    return machine_state.current(orca.host.plugin.storage(), preset_value)


def read_tuning():
    return machine_state.read_tuning(orca.host.plugin.storage(), machine().key)


def write_tuning(state):
    machine_state.write_tuning(orca.host.plugin.storage(), machine().key, state)


def current_steps():
    return float(read_tuning().get("full_steps_per_mm", FULL_STEPS_PER_MM_ESTIMATE))


def current_z_steps():
    """The measured Z value, or None while the user has not tuned Z on this printer."""
    value = read_tuning().get("z_steps_per_mm")
    return float(value) if value is not None else None


def current_profile():
    """The chosen printer, tuned. An untuned Z uses the estimate, so the bass lane works from the start."""
    base = machine().profile
    measured = current_z_steps()
    z_steps = measured if measured is not None else (tuning.Z_STEPS_ESTIMATE if base.z_voice else None)
    return tuning.tuned_profile(base, current_steps(), z_steps)


def volume():
    return machine_state.volume(orca.host.plugin.storage(), machine())


def tones_on():
    """True when the Tab writes Bambu built-in tones instead of moving the head."""
    return machine_state.sound(orca.host.plugin.storage(), machine()) == machine_state.SOUND_NATIVE


def editor_profile():
    """The note editor's profile: the tuned printer at the chosen volume."""
    return machines.with_volume(current_profile(), machine().settings, volume())


def check_connected(profile):
    """The tested Bambu start sequence may only go to an X1 Carbon, never to another Bambu model."""
    if profile.start_family != "bambu":
        return
    try:
        selected = orca.host.selected_printer()
    except RuntimeError:
        return
    model_id = selected.get("model_id") if selected else None
    if model_id and model_id not in printers.X1_CARBON_MODEL_IDS:
        raise SafetyError("the connected printer is not the X1 Carbon in the printer preset")


def own_printer_file(path):
    """Only files this plugin wrote may be handed to OrcaSlicer."""
    storage = os.path.realpath(orca.host.plugin.storage())
    target = os.path.realpath(str(path))
    inside = os.path.commonpath([storage, target]) == storage
    if not (inside and target.endswith(PRINTER_FILE_SUFFIX) and os.path.isfile(target)):
        raise ValueError("only a printer file made by Motor Music can be opened")
    return target


def write_package(name, result, profile=None):
    path = storage_path(name)
    content = package.checked_gcode_3mf(result.gcode, result.seconds, profile or current_profile())
    with open(path, "wb") as handle:
        handle.write(content)
    return path


class MotorMusicPage(orca.pages.PagesPluginCapabilityBase):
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
            "song": self._song,
            "tuning_file": self._tuning_file,
            "tuning_apply": self._tuning_apply,
            "tuning_reset": self._tuning_reset,
            "z_tuning_file": self._z_tuning_file,
            "z_tuning_apply": self._z_tuning_apply,
            "z_tuning_reset": self._z_tuning_reset,
            "score_limits": lambda _data: self._send_limits(),
            "machine_set": self._machine_set,
            "score_check": lambda data: self.post_message(editor.check_reply(data, editor_profile(), tones_on())),
            "sound_set": self._sound_set,
            "volume_set": self._volume_set,
            "score_build": self._score_build,
            "open_file": lambda data: self.post_message({"type": "opened", "ok": plate.open_in_orca(own_printer_file(data["path"]))}),
            "score_save": lambda data: self.post_message(editor.save_reply(orca.host.plugin.storage(), data)),
            "score_list": lambda _data: self.post_message(editor.list_reply(orca.host.plugin.storage())),
            "score_load": lambda data: self.post_message(editor.load_reply(orca.host.plugin.storage(), data, current_profile(), tones_on())),
            "score_import": lambda data: self.post_message(editor.import_reply(data, current_profile(), tones_on())),
        }
        handler = handlers.get(data.get("cmd"))
        if handler is None:
            return
        try:
            handler(data)
        except EXPECTED_ERRORS as error:
            self.post_message({"type": "error", "message": str(error)})

    def _send_limits(self):
        self.post_message(editor.limits_reply(editor_profile(), current_z_steps() is None, tones_on()))

    def _sound_set(self, data):
        machine_state.set_sound(orca.host.plugin.storage(), machine(), data.get("mode"))
        self._init(data)
        self._send_limits()

    def _volume_set(self, data):
        machine_state.set_volume(orca.host.plugin.storage(), machine(), data.get("value"))
        self._init(data)
        self._send_limits()

    def _machine_set(self, data):
        machine_state.set_structure(orca.host.plugin.storage(), preset_value, data.get("structure"))
        self._init(data)
        self._send_limits()

    def _init(self, _data):
        self.post_message({
            "type": "init",
            "printer": machine_state.describe(machine()),
            "volume": volume(),
            "sound": machine_state.sound(orca.host.plugin.storage(), machine()),
            "steps": current_steps(),
            "default_steps": FULL_STEPS_PER_MM_ESTIMATE,
            "z_steps": current_z_steps(),
        })

    def _song(self, data):
        check_connected(current_profile())
        midi_bytes = song.builtin_test_midi() if data.get("builtin") else base64.b64decode(data["data"], validate=True)
        title = data.get("name") or DEFAULT_TITLE
        voices = int(data.get("voices", DEFAULT_VOICES))
        result = song.build_song(midi_bytes, title, current_profile(), voices)
        self.post_message({
            "type": "song",
            "path": write_package(SONG_FILE, result),
            "name": title,
            "notes": [[note.pitch, note.start, note.duration, note.channel] for note in result.notes[:MAX_ROLL_NOTES]],
            "seconds": result.seconds,
            "music_seconds": result.music_seconds,
            "transpose": result.transpose,
            "folded": result.folded,
            "dropped": result.dropped,
            "low": result.low_pitch,
            "high": result.high_pitch,
        })

    def _score_build(self, data):
        if tones_on():
            self._tone_build(data)
            return
        profile = editor_profile()
        check_connected(profile)
        result, octaves = editor.build(data, profile, machines.target_octaves(volume()))
        self.post_message({
            "type": "score_built",
            "path": write_package(EDITOR_FILE, result, profile),
            "seconds": result.seconds,
            "music_seconds": result.music_seconds,
            "octaves": octaves,
        })

    def _tone_build(self, data):
        profile = current_profile()
        check_connected(profile)
        text, seconds = editor.build_tones(data, profile, volume())
        path = storage_path(EDITOR_FILE)
        with open(path, "wb") as handle:
            handle.write(package.checked_gcode_3mf(text, seconds, profile, native=True))
        self.post_message({"type": "score_built", "path": path, "seconds": seconds, "music_seconds": seconds, "octaves": 0})

    def _tuning_file(self, _data):
        check_connected(current_profile())
        steps = current_steps()
        result = song.build_tuning_tone(current_profile())
        path = write_package(TUNING_FILE, result)
        write_tuning({**read_tuning(), "reference_steps_per_mm": steps})
        self.post_message({
            "type": "tuning_file",
            "path": path,
            "expected_hz": tuning.REFERENCE_HERTZ,
            "seconds": result.seconds,
        })

    def _tuning_apply(self, data):
        state = read_tuning()
        steps_used = float(state.get("reference_steps_per_mm", current_steps()))
        steps = tuning.corrected_steps(steps_used, float(data["hz"]))
        write_tuning({**state, "full_steps_per_mm": steps})
        self.post_message({"type": "tuning", "steps": steps})

    def _tuning_reset(self, _data):
        kept = {key: value for key, value in read_tuning().items() if key in ("z_steps_per_mm", "volume")}
        write_tuning(kept)
        self.post_message({"type": "tuning", "steps": FULL_STEPS_PER_MM_ESTIMATE})

    def _z_tuning_file(self, _data):
        check_connected(current_profile())
        result = song.build_z_tuning_tone(current_profile())
        self.post_message({"type": "z_tuning_file", "path": write_package(Z_TUNING_FILE, result), "seconds": result.seconds})

    def _z_tuning_apply(self, data):
        z_steps = tuning.z_steps_from_reading(float(data["hz"]))
        write_tuning({**read_tuning(), "z_steps_per_mm": z_steps})
        self.post_message({"type": "z_tuning", "z_steps": z_steps})

    def _z_tuning_reset(self, _data):
        state = read_tuning()
        state.pop("z_steps_per_mm", None)
        write_tuning(state)
        self.post_message({"type": "z_tuning", "z_steps": None})


@orca.plugin
class MotorMusicPlugin(orca.base):
    def register_capabilities(self):
        orca.register_capability(MotorMusicPage)
