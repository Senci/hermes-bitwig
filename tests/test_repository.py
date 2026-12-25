"""Checks on the repository's text: tool names, personal paths, fixtures."""

import re
import subprocess

from support import EXPORT, ROOT, SKILL, assert_schema_valid, pack

# Every tool registered by agent-bridge-for-bitwig 2.2.0 (src/tools.mjs)
BRIDGE_TOOLS = set("""
bitwig_actions bitwig_arrange_launcher_clips bitwig_browser_search bitwig_create_track bitwig_cue_markers
bitwig_delete bitwig_device_parameters bitwig_devices bitwig_edit_clip bitwig_edit_scene bitwig_insert_device
bitwig_insert_sample bitwig_invoke_action bitwig_launch bitwig_launcher bitwig_read_clip bitwig_set_device
bitwig_set_device_parameters bitwig_set_track bitwig_status bitwig_track_meters bitwig_tracks bitwig_transport
bitwig_write_clip
""".split())


def test_skill_names_only_tools_the_bridge_has():
    assert len(BRIDGE_TOOLS) == 24
    used = {}
    for path in SKILL.parent.rglob("*"):
        if path.is_file() and "__pycache__" not in path.parts:
            for name in re.findall(r"bitwig_[a-z]+(?:_[a-z]+)*", path.read_text("utf-8")):
                used.setdefault(name, path.relative_to(ROOT).as_posix())
    assert used
    assert {name: path for name, path in used.items() if name not in BRIDGE_TOOLS} == {}


def test_no_home_directory_paths():
    # Tracked files and new files that are not ignored
    listed = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                            cwd=ROOT, capture_output=True, check=True).stdout.decode().split("\0")
    home = re.compile(rb"(?<![\w.])(?:/home/|/Users/|[A-Za-z]:\\+Users\\+)\w")
    found = [name for name in listed if name and (ROOT / name).is_file() and home.search((ROOT / name).read_bytes())]
    assert found == []


def test_export_fixture_matches_the_schema(tmp_path):
    file = pack(tmp_path / "export.dawproject", (EXPORT / "project.xml").read_text("utf-8"))
    assert_schema_valid(file, tmp_path)
