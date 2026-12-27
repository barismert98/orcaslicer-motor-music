"""Wraps G-code in a minimal .gcode.3mf with no model, so the file holds nothing to re-slice."""
from __future__ import annotations

import hashlib
import io
import json
import re
import zipfile
from xml.sax.saxutils import escape

from . import safety
from .errors import SafetyError
from .limits import MachineProfile

GCODE_MEMBER = "Metadata/plate_1.gcode"
PROJECT_SETTINGS_MEMBER = "Metadata/project_settings.config"
# Presets that live only inside a project. OrcaSlicer looks them up by name when it reads the settings above.
EMBEDDED_PRESET_MEMBER = re.compile(r"Metadata/(?:process|filament|machine)_settings_\d+\.config$")
NO_SETTINGS_MESSAGE = "OrcaSlicer's copy of your project holds no settings, so nothing was opened"
ZIP_TIMESTAMP = (2026, 1, 1, 0, 0, 0)  # fixed, so identical input makes identical files

CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
 <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
 <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
 <Default Extension="gcode" ContentType="text/x.gcode"/>
</Types>
"""
ROOT_RELATIONSHIPS = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
 <Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>
</Relationships>
"""
EMPTY_MODEL = """<?xml version="1.0" encoding="UTF-8"?>
<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">
 <metadata name="Application">BambuStudio-02.08.01.55</metadata>
 <metadata name="OrcaSlicer">{orca_version}</metadata>
 <metadata name="BambuStudio:3mfVersion">1</metadata>
 <resources/>
 <build/>
</model>
"""
MODEL_SETTINGS = """<?xml version="1.0" encoding="UTF-8"?>
<config>
  <plate>
    <metadata key="plater_id" value="1"/>
    <metadata key="plater_name" value=""/>
    <metadata key="locked" value="false"/>
    <metadata key="gcode_file" value="Metadata/plate_1.gcode"/>
  </plate>
</config>
"""
MODEL_SETTINGS_RELATIONSHIPS = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
 <Relationship Target="/Metadata/plate_1.gcode" Id="rel-1" Type="http://schemas.bambulab.com/package/2021/gcode"/>
</Relationships>
"""
SLICE_INFO = """<?xml version="1.0" encoding="UTF-8"?>
<config>
  <header>
    <header_item key="X-BBL-Client-Type" value="slicer"/>
  </header>
  <plate>
    <metadata key="index" value="1"/>
    <metadata key="nozzle_diameters" value="0.4"/>
    <metadata key="prediction" value="{seconds}"/>
    <metadata key="weight" value="0.00"/>
    <metadata key="outside" value="false"/>
    <metadata key="support_used" value="false"/>
    <metadata key="filament_maps" value="1"/>
    <filament id="1" tray_info_idx="GFA00" type="PLA" color="#F4F1E8" used_m="0.00" used_g="0.00" group_id="0" nozzle_diameter="0.40" volume_type="Standard" used_for_object="true" used_for_support="false"/>
    <nozzle id="0" extruder_id="1" nozzle_diameter="0.4" volume_type="Standard"/>
  </plate>
</config>
"""


def _write(archive: zipfile.ZipFile, name: str, payload: bytes) -> None:
    member = zipfile.ZipInfo(name, ZIP_TIMESTAMP)
    member.compress_type = zipfile.ZIP_DEFLATED
    archive.writestr(member, payload)


def settings_from_project(project) -> dict:
    """The settings members of a project OrcaSlicer wrote (a path or a file object), unchanged.

    OrcaSlicer loads a song file's settings over the user's: presets, plate type, filament colors. With the
    user's own settings inside, that load changes nothing. A partial set would reset what it leaves out.
    """
    try:
        with zipfile.ZipFile(project) as archive:
            members = {
                name: archive.read(name) for name in archive.namelist()
                if name == PROJECT_SETTINGS_MEMBER or EMBEDDED_PRESET_MEMBER.match(name)
            }
        if not isinstance(json.loads(members[PROJECT_SETTINGS_MEMBER]), dict):
            raise SafetyError(NO_SETTINGS_MESSAGE)
    except (zipfile.BadZipFile, KeyError, json.JSONDecodeError, UnicodeDecodeError) as error:
        raise SafetyError(NO_SETTINGS_MESSAGE) from error
    return members


def gcode_3mf(text: str, seconds: float, orca_version: str, settings: dict) -> bytes:
    """orca_version is the running OrcaSlicer's: an older tag can make it treat the file as foreign.

    settings comes from settings_from_project.
    """
    payload = text.encode("utf8")
    members = {
        "[Content_Types].xml": CONTENT_TYPES,
        "_rels/.rels": ROOT_RELATIONSHIPS,
        "3D/3dmodel.model": EMPTY_MODEL.format(orca_version=escape(orca_version)),
        "Metadata/model_settings.config": MODEL_SETTINGS,
        "Metadata/_rels/model_settings.config.rels": MODEL_SETTINGS_RELATIONSHIPS,
        "Metadata/slice_info.config": SLICE_INFO.format(seconds=round(seconds)),
        GCODE_MEMBER + ".md5": hashlib.md5(payload).hexdigest().upper(),
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, content in members.items():
            _write(archive, name, content.encode("utf8"))
        for name, content in settings.items():
            _write(archive, name, content)
        _write(archive, GCODE_MEMBER, payload)
    return buffer.getvalue()


def checked_gcode_3mf(text: str, seconds: float, profile: MachineProfile, orca_version: str, settings: dict) -> bytes:
    """Packs only text that passes the safety gate."""
    safety.check_gcode(text, profile)
    return gcode_3mf(text, seconds, orca_version, settings)
