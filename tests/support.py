"""Helpers shared by the tests. They use the script only through its command line."""

import copy
import json
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "plugin/skills/bitwig"
SCRIPT = SKILL / "scripts/dawproject.py"
SCHEMA = ROOT / "tests/schema"
EXPORT = ROOT / "tests/fixtures/bitwig-export"
RECORDED = ROOT / "tests/fixtures/bitwig-6-export"
SONG = json.loads((ROOT / "tests/fixtures/song.json").read_text("utf-8"))
MISSING = object()


def run(*args, **options):
    """Run the script and return the finished process."""
    command = [sys.executable, "-B", str(SCRIPT), *map(str, args)]
    result = subprocess.run(command, capture_output=True, encoding="utf-8", timeout=60, **options)
    assert "Traceback" not in result.stderr, result.stderr
    return result


def documented_example():
    text = (SKILL / "references/song-format.md").read_text("utf-8")
    return json.loads(re.search(r"```json\n(.*?)```", text, re.S).group(1))


def edited(song, *changes):
    """Copy a song and set (or, with MISSING, delete) values at paths like 'clips.0.name'."""
    song = copy.deepcopy(song)
    for path, value in changes:
        *parents, last = [int(key) if key.isdigit() else key for key in path.split(".")]
        target = song
        for key in parents:
            target = target[key]
        if value is MISSING:
            del target[last]
        else:
            target[last] = value
    return song


def save(path, song):
    path.write_text(json.dumps(song), "utf-8")
    return path


def write(folder, song, name="out"):
    """Write a song through the script and return the new file."""
    out = folder / f"{name}.dawproject"
    result = run("write", save(folder / f"{name}.json", song), out)
    assert result.returncode == 0, result.stderr
    return out


def compare(folder, song, file):
    return run("compare", save(folder / "expected.json", song), file)


def pack(path, project, metadata=None):
    """Zip XML text into a .dawproject file."""
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("project.xml", project)
        archive.writestr("metadata.xml", metadata or (EXPORT / "metadata.xml").read_text("utf-8"))
    return path


def project_xml(file):
    with zipfile.ZipFile(file) as archive:
        return ET.fromstring(archive.read("project.xml"))


def assert_schema_valid(file, folder):
    assert shutil.which("xmllint"), "xmllint is required (libxml2, Debian package libxml2-utils)"
    with zipfile.ZipFile(file) as archive:
        for member, schema in (("project.xml", "Project.xsd"), ("metadata.xml", "MetaData.xsd")):
            xml = folder / member
            xml.write_bytes(archive.read(member))
            command = ["xmllint", "--nonet", "--noout", "--schema", SCHEMA / schema, xml]
            result = subprocess.run(command, capture_output=True, encoding="utf-8")
            assert result.returncode == 0, result.stderr


def track_named(root, name):
    return next(track for track in root.iter("Track") if track.get("name") == name)


def arrangement_notes(root, track_name):
    """Play one track of the arrangement by the DAWproject rules, independently of the script.

    Returns sorted (beat, pitch, duration, channel), rounded to 3 digits. Reads beats only.
    """
    arrangement = root.find("Arrangement")
    assert not [e for e in arrangement.iter() if "seconds" in (e.get("timeUnit"), e.get("contentTimeUnit"))]
    track = track_named(root, track_name).get("id")
    clips = {id(c): c for lane in arrangement.iter() if lane.get("track") == track for c in lane.iter("Clip")}
    played = []
    for clip in clips.values():
        start, length = float(clip.get("time")), float(clip.get("duration"))
        begin, offset = float(clip.get("playStart", 0)), 0.0
        looped = clip.get("loopEnd") is not None
        while offset < length:
            end = float(clip.get("loopEnd")) if looped else begin + length
            for note in clip.iter("Note"):
                beat = offset + float(note.get("time")) - begin
                if begin <= float(note.get("time")) < end and beat < length:
                    duration = min(float(note.get("duration")), length - beat)
                    played.append((round(start + beat, 3), int(note.get("key")), round(duration, 3), int(note.get("channel"))))
            offset += end - begin
            begin = float(clip.get("loopStart", 0))
    return sorted(played)
