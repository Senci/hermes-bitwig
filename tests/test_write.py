"""`write`: valid files, exact units, clear refusals, nothing overwritten or left behind."""

import json
import resource

import pytest
from support import (
    MISSING, ROOT, SONG, arrangement_notes, assert_schema_valid, compare, documented_example,
    edited, project_xml, run, save, track_named, write,
)

BRIEFS = ROOT / "tests/briefs"
MINIMAL = {"format": 1, "title": "Minimal", "tempo": 120, "tracks": [{"name": "Lead"}]}
LIMITS_LOW = edited(
    SONG, ("title", "x"), ("tempo", 20), ("timeSignature", "1/1"), ("tracks.1.volumeDb", -120), ("tracks.1.pan", -1),
    ("clips.0.stepsPerBeat", 1), ("clips.0.notes.0", {"beat": 0, "pitch": 0, "velocity": 1, "duration": 0.01, "channel": 0}),
)
LIMITS_HIGH = edited(
    SONG, ("title", "x" * 120), ("tempo", 666), ("timeSignature", "7/32"), ("tracks.1.volumeDb", 6), ("tracks.1.pan", 1),
    ("clips.0.lengthBeats", 512), ("clips.0.stepsPerBeat", 32),
    ("clips.0.notes.0", {"beat": 511, "pitch": 127, "velocity": 127, "duration": 1, "channel": 15}),
)
# Within 0.000001 beats of the grid of thirds and of the clip's end at beat 2
ROUNDED = edited(SONG, ("clips.2.notes.1.beat", 0.333333), ("clips.2.notes.2.beat", 1.666667),
                 ("clips.2.notes.2.duration", 0.333334))
# 512 beats x 32 steps: the finest grid that reaches the end of this loop
LONG_LOOP = edited(SONG, ("clips.0.loop", {"enabled": False, "startBeats": 8, "lengthBeats": 504}), ("clips.0.stepsPerBeat", 32))
SPACES = edited(MINIMAL, ("title", " x "), ("tracks.0.name", " Lead "), ("markers", [{"name": " A ", "positionBeats": 0}]))
VALID = {
    "documented": documented_example(), "full": SONG, "minimal": MINIMAL, "low": LIMITS_LOW, "high": LIMITS_HIGH,
    "rounded": ROUNDED, "spaces": SPACES, "long loop": LONG_LOOP,
    **{path.relative_to(BRIEFS).as_posix(): json.loads(path.read_text("utf-8")) for path in sorted(BRIEFS.rglob("*.json"))},
}


@pytest.mark.parametrize("song", VALID.values(), ids=VALID.keys())
def test_valid_song_round_trips_and_matches_the_schema(tmp_path, song):
    out = write(tmp_path, song)
    assert_schema_valid(out, tmp_path)
    result = compare(tmp_path, song, out)
    assert result.returncode == 0, result.stdout


def test_edit_brief_asks_for_a_change(tmp_path):
    before = write(tmp_path, VALID["edit-existing/before.json"])
    assert compare(tmp_path, VALID["edit-existing/expected.json"], before).returncode == 1


def test_units_in_the_xml(tmp_path):
    root = project_xml(write(tmp_path, SONG))
    assert float(root.find("Transport/Tempo").get("value")) == pytest.approx(97.5)
    signature = root.find("Transport/TimeSignature")
    assert (signature.get("numerator"), signature.get("denominator")) == ("6", "8")

    expected = {"Bass & <Sub>": (0.501187, 0.25, "false"), "Keys": (1.412538, 1, "true"), "Vox": (1e-6, 0, "false")}
    for name, (volume, pan, mute) in expected.items():
        channel = track_named(root, name).find("Channel")
        assert channel.find("Volume").get("unit") == "linear"
        assert float(channel.find("Volume").get("value")) == pytest.approx(volume, rel=0.01)
        assert channel.find("Pan").get("unit") == "normalized"
        assert float(channel.find("Pan").get("value")) == pytest.approx(pan)
        assert channel.find("Mute").get("value") == mute

    velocities = {int(n.get("key")): float(n.get("vel")) for n in root.iter("Note")}
    assert velocities[36] == pytest.approx(1)
    assert velocities[38] == pytest.approx(1 / 127, abs=1e-5)
    assert velocities[60] == pytest.approx(100 / 127, abs=1e-5)


def test_arrangement_sounds_as_described(tmp_path):
    root = project_xml(write(tmp_path, SONG))
    assert arrangement_notes(root, "Bass & <Sub>") == [
        # 4-beat loop filling 10 beats
        (0, 36, 0.5, 0), (3, 38, 1, 15), (4, 36, 0.5, 0), (7, 38, 1, 15), (8, 36, 0.5, 0),
        # 2-beat triplet loop filling 3 beats
        (10, 40, 0.25, 0), (10.333, 41, 0.25, 0), (11.667, 42, 0.25, 0), (12, 40, 0.25, 0), (12.333, 41, 0.25, 0),
    ]
    # Not looped: plays once although its entry is twice as long
    assert arrangement_notes(root, "Keys") == [(1.75, 60, 1, 0), (1.75, 64, 1, 0)]


def test_inspect_json_returns_the_song(tmp_path):
    result = run("inspect", "--json", write(tmp_path, SONG))
    assert result.returncode == 0, result.stderr
    song = json.loads(result.stdout)
    assert (song["format"], song["title"], song["timeSignature"]) == (1, SONG["title"], "6/8")
    assert [scene["name"] for scene in song["scenes"]] == ["Verse", "Empty", "Break"]
    assert song["markers"] == [{"name": "Verse", "positionBeats": 0}, {"name": "Break", "positionBeats": 10.5}]

    late = next(clip for clip in song["clips"] if clip["id"] == song["scenes"][2]["clips"][0])
    assert (late["name"], late["track"], late["lengthBeats"]) == ("Late", "Keys", 8)
    assert late["loop"] == {"enabled": True, "startBeats": 4, "lengthBeats": 4}
    [note] = late["notes"]
    assert note["beat"] == pytest.approx(4 + 1 / 960, abs=1e-5)
    assert (note["pitch"], note["velocity"]) == (72, 64)

    again = write(tmp_path, song, "again")
    assert compare(tmp_path, SONG, again).returncode == 0


def test_inspect_summary_names_the_content(tmp_path):
    result = run("inspect", write(tmp_path, SONG))
    assert result.returncode == 0, result.stderr
    for text in (SONG["title"], "97.5", "6/8", "Bass & <Sub>", "Keys", "Vox", "Verse", "Break"):
        assert text in result.stdout


def test_defaults_are_the_documented_ones(tmp_path):
    clip = {"id": "a", "track": "Lead", "name": "A", "lengthBeats": 2, "notes": [{"beat": 1, "pitch": 60, "duration": 1}]}
    use = {"scenes": [{"name": "S", "clips": ["a"]}], "arrangement": [{"clip": "a", "startBeats": 0, "lengthBeats": 6}]}
    short = {**MINIMAL, "clips": [clip], **use}
    full = edited(
        short, ("timeSignature", "4/4"), ("markers", []),
        ("tracks.0", {"name": "Lead", "kind": "instrument", "volumeDb": 0, "pan": 0, "mute": False}),
        ("clips.0.loop", {"enabled": True, "startBeats": 0, "lengthBeats": 2}), ("clips.0.stepsPerBeat", 4),
        ("clips.0.notes.0", {"beat": 1, "pitch": 60, "duration": 1, "velocity": 100, "channel": 0,
                             "timbre": 0, "pan": 0, "gainDb": 0, "muted": False}),
    )
    assert compare(tmp_path, full, write(tmp_path, short, "short")).returncode == 0
    assert compare(tmp_path, short, write(tmp_path, full, "full")).returncode == 0


def test_write_reminds_of_devices(tmp_path):
    result = run("write", save(tmp_path / "song.json", SONG), tmp_path / "out.dawproject")
    assert result.returncode == 0
    assert "Polymer" in result.stdout + result.stderr


REQUIRED = [
    "format", "title", "tempo", "tracks", "tracks.0.name",
    "clips.0.id", "clips.0.track", "clips.0.name", "clips.0.lengthBeats", "clips.0.notes",
    "clips.0.notes.0.beat", "clips.0.notes.0.pitch", "clips.0.notes.0.duration",
    "scenes.0.name", "scenes.0.clips",
    "arrangement.0.clip", "arrangement.0.startBeats", "arrangement.0.lengthBeats",
    "markers.0.name", "markers.0.positionBeats",
]
UNKNOWN = ["", "tracks.0.", "clips.0.", "clips.1.loop.", "clips.0.notes.0.", "scenes.0.", "arrangement.0.", "markers.0."]
WRONG = {
    "format": [2, "1"],
    "title": ["", "x" * 121, 5],
    "tempo": [19.9, 666.1, "120", True, None, float("nan"), float("inf")],
    "timeSignature": ["4", "4/3", "4/64", "0/4", "4/4/4", 4],
    "tracks": [[], {}, "Bass"],
    "clips": [{}, "bass-a"],
    "scenes": [{}],
    "arrangement": [{}],
    "markers": [{}],
    "tracks.1.name": ["", "x" * 121, 5, "Bass & <Sub>"],
    "tracks.1.kind": ["group", None],
    "tracks.1.color": ["red", "#12345", "#GGGGGG", "3366CC"],
    "tracks.1.volumeDb": [-120.1, 6.1, "0", float("-inf")],
    "tracks.1.pan": [-1.01, 1.01],
    "tracks.1.mute": ["no", 0],
    "tracks.0.device": [5],
    "clips.1.id": ["bass-a", 5],
    "clips.0.track": ["Nope", "Vox"],
    "clips.0.name": ["", "x" * 121],
    "clips.0.lengthBeats": [0, -1, 512.5, "4"],
    "clips.0.loop": [True],
    "clips.1.loop.enabled": [1, "yes"],
    "clips.1.loop.startBeats": [-1],
    "clips.1.loop.lengthBeats": [0],
    "clips.0.color": ["blue"],
    "clips.0.stepsPerBeat": [0, 961, 1.5],
    "clips.0.notes": [{}],
    "clips.0.notes.0.beat": [-1, 0.1, "0"],
    "clips.0.notes.0.pitch": [-1, 128, 60.5, "C3", True],
    "clips.0.notes.0.duration": [0, -1, 4.00001],
    "clips.2.notes.1.beat": [0.33333],
    "clips.0.notes.0.velocity": [0, 128, 64.5],
    "clips.0.notes.0.channel": [-1, 16, 0.5],
    # Valid for the live tools, but version 0.1 cannot store them in a file
    "clips.0.notes.0.timbre": [0.5, 2],
    "clips.0.notes.0.pan": [-0.5],
    "clips.0.notes.0.gainDb": [-3],
    "clips.0.notes.0.muted": [True],
    "scenes.1.name": ["", "Verse"],
    "scenes.1.clips": [["nope"], ["bass-a"], "bass-b"],
    "arrangement.0.clip": ["nope"],
    "arrangement.0.startBeats": [-1],
    "arrangement.0.lengthBeats": [0],
    "markers.0.name": [""],
    "markers.0.positionBeats": [-1, "0"],
}
INVALID = (
    [(path, [(path, MISSING)]) for path in REQUIRED]
    + [(f"{prefix}bogus", [(f"{prefix}bogus", 1)]) for prefix in UNKNOWN]
    + [(path, [(path, value)]) for path, values in WRONG.items() for value in values]
    + [
        ("clips.0.stepsPerBeat", [("clips.0.lengthBeats", 512), ("clips.0.stepsPerBeat", 33)]),
        # The grid must also reach the end of the loop, on or off, as in the bridge's requireGridSpan
        *[("clips.0.stepsPerBeat", [("clips.0.loop", {"enabled": on, "startBeats": 8, "lengthBeats": 504.5}),
                                    ("clips.0.stepsPerBeat", 32)]) for on in (True, False)],
        ("scenes.0.clips", [("scenes.0.clips", ["bass-a", "bass-b"])]),  # two clips of one track
        ("arrangement", [("arrangement.1.startBeats", 9.5)]),  # overlap on one track
        ("notes", [("clips.0.notes.1", {"beat": 0, "pitch": 36, "duration": 2})]),  # same beat, pitch, channel
    ]
)


@pytest.mark.parametrize("field, changes", INVALID, ids=lambda v: v if isinstance(v, str) else repr(v[0][1])[:20])
def test_invalid_song_is_refused_and_names_the_field(tmp_path, field, changes):
    song = save(tmp_path / "song.json", edited(SONG, *changes))
    result = run("write", song, tmp_path / "out.dawproject")
    assert result.returncode == 2
    assert field.split(".")[-1] in result.stderr
    assert list(tmp_path.iterdir()) == [song]


def with_notes(*notes):
    return edited(MINIMAL, ("clips", [{"id": "a", "track": "Lead", "name": "A", "lengthBeats": 4, "stepsPerBeat": 12,
                                       "notes": [{"pitch": 60, **note} for note in notes]}]))


def test_note_that_the_next_one_would_shorten_is_refused(tmp_path):
    song = with_notes({"beat": 0.333333, "duration": 1}, {"beat": 2, "duration": 1}, {"beat": 0, "duration": 0.5})
    result = run("write", save(tmp_path / "song.json", song), tmp_path / "out.dawproject")
    assert result.returncode == 2
    [error] = result.stderr.splitlines()
    assert "clips[0].notes[2].duration" in error and "after notes[0] starts" in error


def test_notes_that_touch_or_differ_in_pitch_or_channel_are_valid(tmp_path):
    third = {"duration": 0.333334}  # ends 0.000001 beats after the next start
    write(tmp_path, with_notes({"beat": 0, **third}, {"beat": 0.333333, **third}, {"beat": 0.666667, "duration": 0.333333},
                               {"beat": 1, "duration": 3}, {"beat": 2, "duration": 1, "channel": 1},
                               {"beat": 2, "duration": 1, "pitch": 61}))


@pytest.mark.parametrize("text", ["", "{", "[]", "null"])
def test_unreadable_song_is_refused(tmp_path, text):
    song = tmp_path / "song.json"
    song.write_text(text)
    result = run("write", song, tmp_path / "out.dawproject")
    assert result.returncode == 2 and result.stderr
    assert list(tmp_path.iterdir()) == [song]


def test_missing_song_or_folder_is_refused(tmp_path):
    assert run("write", tmp_path / "none.json", tmp_path / "out.dawproject").returncode == 2
    assert list(tmp_path.iterdir()) == []
    song = save(tmp_path / "song.json", SONG)
    assert run("write", song, tmp_path / "none/out.dawproject").returncode == 2
    assert list(tmp_path.iterdir()) == [song]


def test_existing_file_is_never_overwritten(tmp_path):
    song = save(tmp_path / "song.json", SONG)
    out = tmp_path / "out.dawproject"
    out.write_bytes(b"someone's work")
    before = out.stat()
    result = run("write", song, out)
    assert result.returncode == 2 and result.stderr
    assert out.read_bytes() == b"someone's work"
    assert (out.stat().st_ino, out.stat().st_mtime_ns) == (before.st_ino, before.st_mtime_ns)
    assert sorted(tmp_path.iterdir()) == [out, song]


def test_failed_write_leaves_nothing_behind(tmp_path):
    song = save(tmp_path / "song.json", SONG)
    # Files may not grow past 100 bytes, so the write fails part way as on a full disk
    result = run("write", song, tmp_path / "out.dawproject",
                 preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_FSIZE, (100, 100)))
    assert result.returncode == 2 and result.stderr
    assert list(tmp_path.iterdir()) == [song]
