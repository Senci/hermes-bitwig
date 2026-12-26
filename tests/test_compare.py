"""`compare` and `inspect`: what counts as a difference, a remark, or nothing."""

import json
import xml.etree.ElementTree as ET
import zipfile

import pytest
from support import (
    EXPORT, MISSING, RECORDED, SONG, assert_schema_valid, compare, edited, pack, project_xml, run, save, track_named, write,
)

BASE = {
    "format": 1, "title": "Base", "tempo": 120,
    "tracks": [{"name": "Bass", "volumeDb": -6, "pan": 0.2}, {"name": "Keys"}],
    "clips": [
        {
            "id": "a", "track": "Bass", "name": "A", "lengthBeats": 8, "stepsPerBeat": 960,
            "loop": {"enabled": True, "startBeats": 0, "lengthBeats": 4},
            "notes": [{"beat": 1, "pitch": 36, "velocity": 100, "duration": 1}, {"beat": 3, "pitch": 40, "duration": 0.5}],
        },
        {"id": "b", "track": "Bass", "name": "B", "lengthBeats": 4, "stepsPerBeat": 960,
         "notes": [{"beat": 1, "pitch": 50, "velocity": 100, "duration": 1}]},
    ],
    "scenes": [{"name": "One", "clips": ["a"]}, {"name": "Two", "clips": []}],
    "arrangement": [{"clip": "b", "startBeats": 8, "lengthBeats": 8}],
    "markers": [{"name": "Start", "positionBeats": 4}],
}


def assert_equal(result):
    assert result.returncode == 0, result.stdout + result.stderr


def assert_different(result):
    assert result.returncode == 1, result.stdout + result.stderr
    assert result.stdout.strip()


# path, largest accepted change, smallest rejected change. Clip a is launcher only, clip b arrangement only.
# Note starts must stay on the grid, whose finest step is 1/960 beat: 1 step is 0.00104, 2 steps are 0.00208.
TOLERANCES = [
    ("tempo", 0.009, 0.011),
    ("tracks.0.volumeDb", 0.09, 0.11),
    ("tracks.0.pan", 0.009, 0.011),
    ("clips.0.notes.0.velocity", 1, 2),
    ("clips.0.notes.0.beat", 1 / 960, 2 / 960),
    ("clips.0.notes.0.duration", 0.0019, 0.0021),
    ("clips.0.loop.lengthBeats", 0.0019, 0.0021),
    ("clips.1.notes.0.velocity", 1, 2),
    ("clips.1.notes.0.beat", 1 / 960, 2 / 960),
    ("clips.1.notes.0.duration", 0.0019, 0.0021),
    ("arrangement.0.startBeats", 0.0019, 0.0021),
    ("markers.0.positionBeats", 0.0019, 0.0021),
]


@pytest.mark.parametrize("sign", [1, -1], ids=["up", "down"])
@pytest.mark.parametrize("path, within, beyond", TOLERANCES, ids=[row[0] for row in TOLERANCES])
def test_tolerance(tmp_path, path, within, beyond, sign):
    value = BASE
    for key in path.split("."):
        value = value[int(key) if key.isdigit() else key]
    file = write(tmp_path, BASE)
    assert_equal(compare(tmp_path, edited(BASE, (path, value + sign * within)), file))
    assert_different(compare(tmp_path, edited(BASE, (path, value + sign * beyond)), file))


DIFFERENCES = {
    "time signature": [("timeSignature", "3/4")],
    "mute": [("tracks.0.mute", True)],
    "track missing in the file": [("tracks", BASE["tracks"] + [{"name": "Pad"}])],
    "launcher note missing in the file": [("clips.0.notes", BASE["clips"][0]["notes"] + [{"beat": 2, "pitch": 1, "duration": 1}])],
    "launcher note only in the file": [("clips.0.notes.1", MISSING)],
    "launcher pitch": [("clips.0.notes.0.pitch", 37)],
    "launcher channel": [("clips.0.notes.0.channel", 1)],
    "launcher clip name": [("clips.0.name", "Other")],
    "launcher loop off": [("clips.0.loop.enabled", False)],
    "launcher clip only in the file": [("scenes.0.clips", [])],
    "launcher clip in another scene": [("scenes.0.clips", []), ("scenes.1.clips", ["a"])],
    "scene name": [("scenes.0.name", "Other")],
    "scene missing in the file": [("scenes", BASE["scenes"] + [{"name": "Three", "clips": []}])],
    "arrangement pitch": [("clips.1.notes.0.pitch", 51)],
    "arrangement channel": [("clips.1.notes.0.channel", 1)],
    "arrangement only in the file": [("arrangement", [])],
    "arrangement longer than the file": [("arrangement.0.lengthBeats", 12)],
    "marker name": [("markers.0.name", "Other")],
    "marker missing in the file": [("markers", BASE["markers"] + [{"name": "End", "positionBeats": 16}])],
    "marker only in the file": [("markers", [])],
}


@pytest.mark.parametrize("changes", DIFFERENCES.values(), ids=DIFFERENCES.keys())
def test_difference(tmp_path, changes):
    assert_different(compare(tmp_path, edited(BASE, *changes), write(tmp_path, BASE)))


EQUAL = {
    "title": [("title", "Other")],
    "track order": [("tracks", BASE["tracks"][::-1])],
    "ids": [("clips.0.id", "x"), ("scenes.0.clips", ["x"])],
    "track color": [("tracks.0.color", "#112233")],
    "clip color": [("clips.0.color", "#112233")],
    "device": [("tracks.0.device", "Polymer")],
    "steps per beat": [("clips.0.stepsPerBeat", 4)],
    "arrangement clip name": [("clips.1.name", "Other")],
    "launcher note outside the playable range": [
        ("clips.0.notes", BASE["clips"][0]["notes"] + [{"beat": 5, "pitch": 99, "duration": 1}])],
    "one looped entry or two": [("arrangement", [
        {"clip": "b", "startBeats": 8, "lengthBeats": 4}, {"clip": "b", "startBeats": 12, "lengthBeats": 4}])],
}


@pytest.mark.parametrize("changes", EQUAL.values(), ids=EQUAL.keys())
def test_no_difference(tmp_path, changes):
    other = edited(BASE, *changes)
    assert_equal(compare(tmp_path, other, write(tmp_path, BASE)))
    assert_equal(compare(tmp_path, BASE, write(tmp_path, other, "other")))


def test_arrangement_is_compared_by_what_sounds(tmp_path):
    def song(clips, arrangement):
        return {"format": 1, "title": "Split", "tempo": 120, "tracks": [{"name": "Bass"}],
                "clips": [{"track": "Bass", "name": c["id"], **c} for c in clips], "arrangement": arrangement}

    looped = song(
        [{"id": "loop", "lengthBeats": 2, "notes": [{"beat": 0, "pitch": 36, "duration": 1}, {"beat": 1.5, "pitch": 40, "duration": 0.5}]}],
        [{"clip": "loop", "startBeats": 4, "lengthBeats": 5}],
    )
    # The same notes at beats 4, 5.5, 6, 7.5 and 8, cut into two unlooped clips at beat 5.
    # The last note is longer than its entry, which ends at beat 9.
    off = {"enabled": False}
    split = song(
        [
            {"id": "one", "lengthBeats": 1, "loop": off, "notes": [{"beat": 0, "pitch": 36, "duration": 1}]},
            {"id": "two", "lengthBeats": 6, "loop": off, "notes": [
                {"beat": 0.5, "pitch": 40, "duration": 0.5}, {"beat": 1, "pitch": 36, "duration": 1},
                {"beat": 2.5, "pitch": 40, "duration": 0.5}, {"beat": 3, "pitch": 36, "duration": 3}]},
        ],
        [{"clip": "one", "startBeats": 4, "lengthBeats": 1}, {"clip": "two", "startBeats": 5, "lengthBeats": 4}],
    )
    file = write(tmp_path, looped)
    assert_equal(compare(tmp_path, split, file))
    assert_equal(compare(tmp_path, looped, write(tmp_path, split, "split")))
    assert_different(compare(tmp_path, edited(split, ("clips.1.notes.3.duration", 0.5)), file))
    assert_different(compare(tmp_path, edited(split, ("clips.1.notes.2.beat", 2.25)), file))


def test_empty_extra_track_or_scene_is_a_remark_but_one_with_clips_is_a_difference(tmp_path):
    file = write(tmp_path, BASE)
    without_empty = compare(tmp_path, edited(BASE, ("title", "Other"), ("tracks.1", MISSING), ("scenes.1", MISSING)), file)
    assert_equal(without_empty)
    for remark in ("title is 'Base'", "tracks without note clips that are not in the song: 'Keys'",
                   "scenes without note clips that are not in the song: 'Two'"):
        assert remark in without_empty.stdout

    no_bass = edited(BASE, ("tracks.0", MISSING), ("clips", []), ("scenes.0", MISSING), ("arrangement", []))
    result = compare(tmp_path, no_bass, file)
    assert_different(result)
    assert "tracks['Bass']" in result.stdout and "scenes['One']" in result.stdout


def test_position_of_a_disabled_loop_is_ignored(tmp_path):
    song = edited(BASE, ("clips.0.loop.enabled", False))
    other = edited(song, ("clips.0.loop.startBeats", 2), ("clips.0.loop.lengthBeats", 1))
    assert_equal(compare(tmp_path, other, write(tmp_path, song)))


def test_length_of_a_launcher_clip_counts_only_without_a_loop(tmp_path):
    file = write(tmp_path, LAUNCHER_ONLY)
    for sign in (1, -1):
        assert_equal(compare(tmp_path, edited(LAUNCHER_ONLY, ("clips.0.lengthBeats", 8 + sign * 0.0019)), file))
        assert_different(compare(tmp_path, edited(LAUNCHER_ONLY, ("clips.0.lengthBeats", 8 + sign * 0.0021)), file))
    # BASE loops clip a over its first 4 beats
    assert_equal(compare(tmp_path, edited(BASE, ("clips.0.lengthBeats", 4)), write(tmp_path, BASE, "looped")))


def test_notes_behind_the_loop_survive_a_round_trip(tmp_path):
    notes = BASE["clips"][0]["notes"] + [{"beat": 3.5, "pitch": 41, "duration": 2}, {"beat": 6, "pitch": 42, "duration": 1}]
    file = write(tmp_path, edited(BASE, ("clips.0.notes", notes)))
    inspected = run("inspect", "--json", file)
    assert "does not fit" not in inspected.stderr and "outside" not in inspected.stderr
    song = json.loads(inspected.stdout)
    assert (song["clips"][0]["lengthBeats"], len(song["clips"][0]["notes"])) == (7, 4)
    assert_equal(compare(tmp_path, song, file))


def test_note_that_outlasts_its_clip_is_read_with_a_remark(tmp_path):
    song = {"format": 1, "title": "Long", "tempo": 120, "tracks": [{"name": "Bass"}],
            "clips": [{"id": "a", "track": "Bass", "name": "A", "lengthBeats": 4, "loop": {"enabled": False},
                       "notes": [{"beat": 3, "pitch": 36, "duration": 1}]}],
            "arrangement": [{"clip": "a", "startBeats": 0, "lengthBeats": 4}]}
    root = project_xml(write(tmp_path, song))
    root.find(".//Note").set("duration", "3.0")
    file = pack(tmp_path / "export.dawproject", ET.tostring(root))

    result = compare(tmp_path, song, file)
    assert_equal(result)  # cut at the end of its entry
    assert "lengthBeats" in result.stdout
    inspected = run("inspect", "--json", file)
    assert json.loads(inspected.stdout)["clips"][0]["notes"][0]["duration"] == 3
    assert "lengthBeats" in inspected.stderr


# Files changed by hand after writing: whatever changes the sound is a difference or a remark

FOUR = {
    "format": 1, "title": "Four", "tempo": 120, "tracks": [{"name": "Bass"}],
    "clips": [{"id": "a", "track": "Bass", "name": "A", "lengthBeats": 8, "loop": {"enabled": False},
               "notes": [{"beat": beat, "pitch": 60, "duration": 1} for beat in (0, 2, 4, 6)]}],
    "scenes": [{"name": "One", "clips": ["a"]}, {"name": "Two", "clips": []}],
    "arrangement": [{"clip": "a", "startBeats": 0, "lengthBeats": 8}],
}
LAUNCHER_ONLY = edited(FOUR, ("arrangement", []))
ARRANGEMENT_ONLY = edited(FOUR, ("scenes", []))


def changed(folder, song, change, valid=True):
    """Write the song and apply a change to the root of its project.xml."""
    source = write(folder, song, "source")
    root = project_xml(source)
    source.unlink()  # write refuses to replace it on the next call
    change(root)
    file = pack(folder / "changed.dawproject", ET.tostring(root))
    if valid:
        assert_schema_valid(file, folder)
    return file


def set_on(path, **attributes):
    """Return a change that sets attributes, or deletes those given as None, on the first element at a path."""
    def change(root):
        element = root.find(path)
        for name, value in attributes.items():
            if value is None:
                del element.attrib[name]
            else:
                element.set(name, value)
    return change


@pytest.mark.parametrize("song", [ARRANGEMENT_ONLY, LAUNCHER_ONLY], ids=["arrangement", "launcher"])
def test_play_stop_ends_an_unlooped_clip(tmp_path, song):
    stops_early = compare(tmp_path, song, changed(tmp_path, song, set_on(".//Clip", playStop="4")))
    assert_different(stops_early)
    assert_equal(compare(tmp_path, song, changed(tmp_path, song, set_on(".//Clip", playStop="8"))))
    # Without a duration, playStop - playStart is the length
    assert_equal(compare(tmp_path, song, changed(tmp_path, song, set_on(".//Clip", playStop="8", duration=None))))
    assert_different(compare(tmp_path, song, changed(tmp_path, song, set_on(".//Clip", playStop="4", duration=None))))


def test_play_stop_of_a_looped_clip_is_a_remark(tmp_path):
    song = edited(ARRANGEMENT_ONLY, ("clips.0.loop.enabled", True))
    result = compare(tmp_path, song, changed(tmp_path, song, set_on(".//Clip", playStop="4")))
    assert_equal(result)
    assert "track 'Bass': playStop of looped clips not read (1, in clip 'A')" in result.stdout


@pytest.mark.parametrize("value", ["false", "0"])
def test_deactivated_track(tmp_path, value):
    song = edited(FOUR, ("tracks", [{"name": "Bass"}, {"name": "Spare"}]))
    result = compare(tmp_path, song, changed(tmp_path, song, set_on("Structure/Track[@name='Bass']", loaded=value)))
    assert_different(result)
    assert "track 'Bass' is deactivated" in result.stdout
    # A track the song does not have
    result = compare(tmp_path, FOUR, changed(tmp_path, song, set_on("Structure/Track[@name='Spare']", loaded=value)))
    assert_equal(result)
    assert "track 'Spare' is deactivated" in result.stdout


def test_group_state_is_a_remark_that_names_its_tracks(tmp_path):
    def group(root):
        structure, bass = root.find("Structure"), track_named(root, "Bass")
        structure.remove(bass)
        structure.insert(0, ET.Element("Track", contentType="tracks", loaded="false", name="Band"))
        structure[0].append(bass)
    result = compare(tmp_path, FOUR, changed(tmp_path, FOUR, group))
    assert_equal(result)
    assert "group track 'Band'" in result.stdout and "deactivated, holds 'Bass'" in result.stdout


def test_missing_time_signature(tmp_path):
    def remove(root):
        root.find("Transport").remove(root.find("Transport/TimeSignature"))
    file = changed(tmp_path, FOUR, remove)
    result = compare(tmp_path, FOUR, file)
    assert_equal(result)
    assert "no time signature; 4/4 is assumed" in result.stdout
    assert_different(compare(tmp_path, edited(FOUR, ("timeSignature", "3/4")), file))


def test_booleans_may_be_digits(tmp_path):
    muted = edited(FOUR, ("tracks.0.mute", True))
    file = changed(tmp_path, FOUR, set_on(".//Mute", value="1"))
    assert_different(compare(tmp_path, FOUR, file))
    assert_equal(compare(tmp_path, muted, file))
    assert_equal(compare(tmp_path, FOUR, changed(tmp_path, FOUR, set_on(".//Mute", value="0"))))
    assert "track 'Bass': is soloed" in compare(
        tmp_path, FOUR, changed(tmp_path, FOUR, set_on(".//Channel", solo="1"))).stdout
    # Bitwig 5.3 writes enable, which the schema lacks
    assert_different(compare(tmp_path, FOUR, changed(tmp_path, FOUR, set_on(".//Clip", enable="0"), valid=False)))
    assert_equal(compare(tmp_path, FOUR, changed(tmp_path, FOUR, set_on(".//Clip", enable="1"), valid=False)))
    unclear = compare(tmp_path, FOUR, changed(tmp_path, FOUR, set_on(".//Mute", value="maybe"), valid=False))
    assert unclear.returncode == 2 and "Mute" in unclear.stderr


NOTES = '<Notes><Note time="0" duration="1" channel="0" key="72" vel="0.8" rel="0.8"/></Notes>'
AUDIO = '<Audio channels="1" duration="1" sampleRate="48000"><File path="a.wav"/></Audio>'
EXTRA = 'name="Extra" time="8" duration="8"'
# Content that is not evaluated. {} is a timeline: notes or audio.
UNREAD_CLIPS = {
    "nested clips": f'<Clip {EXTRA}><Clips><Clip time="0" duration="8">{{}}</Clip></Clips></Clip>',
    "clips in lanes": f'<Clip {EXTRA}><Lanes><Clips><Clip time="0" duration="8">{{}}</Clip></Clips></Lanes></Clip>',
    "warps": f'<Clip {EXTRA}><Warps contentTimeUnit="beats">{{}}<Warp time="0" contentTime="0"/></Warps></Clip>',
    "no length": '<Clip name="Extra" time="8">{}</Clip>',
}
REFERENCE = f'<Clip {EXTRA} reference="{{}}"/>'


def add_to(path, xml):
    return lambda root: root.find(path).append(ET.fromstring(xml))


def lane(root, name="Bass"):
    return root.find(f"Arrangement/Lanes/Lanes[@track='{track_named(root, name).get('id')}']")


def assert_unread(result):
    assert_different(result)
    assert "1 difference\n" in result.stdout
    assert result.stdout.startswith("track 'Bass': clip 'Extra'"), result.stdout


@pytest.mark.parametrize("place", ["Arrangement//Clips", "Scenes/Scene[2]//ClipSlot"], ids=["arrangement", "launcher"])
@pytest.mark.parametrize("clip", UNREAD_CLIPS.values(), ids=UNREAD_CLIPS.keys())
def test_clip_form_that_is_not_read(tmp_path, clip, place):
    assert_unread(compare(tmp_path, FOUR, changed(tmp_path, FOUR, add_to(place, clip.format(NOTES)))))
    audio = compare(tmp_path, FOUR, changed(tmp_path, FOUR, add_to(place, clip.format(AUDIO))))
    assert_equal(audio)
    assert "Remark: track 'Bass': " in audio.stdout and "(1, in clip 'Extra')" in audio.stdout


@pytest.mark.parametrize("place", ["Arrangement//Clips", "Scenes/Scene[2]//ClipSlot"], ids=["arrangement", "launcher"])
def test_clip_that_refers_to_other_content(tmp_path, place):
    def refer(root):
        add_to(place, REFERENCE.format(root.find(".//Clip/Notes").get("id")))(root)
    assert_unread(compare(tmp_path, FOUR, changed(tmp_path, FOUR, refer)))
    assert_unread(compare(tmp_path, FOUR, changed(tmp_path, FOUR, add_to(place, REFERENCE.format("nowhere")), valid=False)))


def test_second_content_or_clip_that_the_schema_forbids(tmp_path):
    second = compare(tmp_path, FOUR, changed(tmp_path, FOUR, add_to(".//Clip", NOTES), valid=False))
    assert_different(second)
    assert "track 'Bass': clip 'A'" in second.stdout
    clip = f'<Clip {EXTRA}>{NOTES}</Clip>'
    assert_unread(compare(tmp_path, FOUR, changed(tmp_path, FOUR, add_to("Scenes//ClipSlot", clip), valid=False)))


def test_notes_without_a_clip_or_in_an_unusual_place(tmp_path):
    result = compare(tmp_path, FOUR, changed(tmp_path, FOUR, lambda root: lane(root).append(ET.fromstring(NOTES))))
    assert_different(result)
    assert "track 'Bass': notes in a Notes element not read" in result.stdout

    def clips_in_scene(root):
        clips = ET.fromstring(f'<Clips track="{track_named(root, "Bass").get("id")}"><Clip {EXTRA}>{NOTES}</Clip></Clips>')
        root.find("Scenes/Scene[2]/Lanes").append(clips)
    result = compare(tmp_path, FOUR, changed(tmp_path, FOUR, clips_in_scene))
    assert_different(result)
    assert "track 'Bass': notes in a Clips element not read" in result.stdout

    # A clip on the master lane whose notes are scoped to a track of the song
    def scoped(root):
        notes = NOTES.replace("<Notes", f'<Notes track="{track_named(root, "Bass").get("id")}"')
        lane(root, "Master").find("Clips").append(ET.fromstring(f"<Clip {EXTRA}>{notes}</Clip>"))
    result = compare(tmp_path, FOUR, changed(tmp_path, FOUR, scoped))
    assert_different(result)
    assert "track 'Master': clip 'Extra' at beat 8: clip not read" in result.stdout


def test_unread_notes_on_other_tracks(tmp_path):
    clip = UNREAD_CLIPS["nested clips"].format(NOTES)
    song = edited(FOUR, ("tracks", [{"name": "Bass"}, {"name": "Spare"}]))
    spare = compare(tmp_path, FOUR, changed(tmp_path, song, lambda root: lane(root, "Spare").find("Clips").append(ET.fromstring(clip))))
    assert_different(spare)
    assert "tracks['Spare']: holds clips but is not in the song" in spare.stdout
    master = compare(tmp_path, FOUR, changed(tmp_path, FOUR, lambda root: lane(root, "Master").find("Clips").append(ET.fromstring(clip))))
    assert_equal(master)
    assert "track 'Master': clip not read (1, in clip 'Extra')" in master.stdout


def test_inspect_remarks_on_unread_notes(tmp_path):
    file = changed(tmp_path, FOUR, add_to("Arrangement//Clips", REFERENCE.format("nowhere")), valid=False)
    for command in (("inspect", file), ("inspect", "--json", file)):
        result = run(*command)
        assert result.returncode == 0
        assert "Remark: track 'Bass': clip 'Extra' at beat 8: content stored elsewhere" in result.stdout + result.stderr


IN_CLIP_A = "not read (1, in clip 'A')"
VOLUME = "Structure/Track/Channel/Volume"
SEND = '<Sends><Send><Volume unit="decibel" value="-6"/></Send></Sends>'
REMARKS = {
    "fade": (set_on(".//Clip", fadeInTime="1"), f"track 'Bass': fades {IN_CLIP_A}"),
    "unknown clip attribute": (set_on(".//Clip", gain="2"), f"track 'Bass': Clip attribute 'gain' {IN_CLIP_A}"),
    "unknown note attribute": (set_on(".//Note", chance="0.5"), f"track 'Bass': Note attribute 'chance' {IN_CLIP_A}"),
    "release velocity": (set_on(".//Note", rel="0.1"), f"track 'Bass': release velocities {IN_CLIP_A}"),
    "no velocity": (set_on(".//Note", vel=None, rel=None), "track 'Bass': notes without a velocity, read as 100 (1, in clip 'A')"),
    "note expression": (add_to(".//Note", '<Points><Target expression="gain"/></Points>'), f"track 'Bass': note expressions {IN_CLIP_A}"),
    "unusable loop": (set_on(".//Clip", loopStart="4", loopEnd="4"), "track 'Bass': loops without length"),
    "no volume": (set_on(VOLUME, value=None), "track 'Bass': levels missing or in an unknown unit; volume 0 dB assumed"),
    "send in decibel": (lambda root: root.find("Structure/Track/Channel").insert(2, ET.fromstring(SEND)), "track 'Bass': send"),
    "output": (lambda root: root.find("Structure/Track/Channel").set("destination", root.find(".//Volume").get("id")),
               "track 'Bass': its output"),
    "loose channel": (add_to("Structure", '<Channel name="Bus"/>'), "Channel 'Bus' outside the tracks"),
    "tempo automation": (add_to("Arrangement", '<TempoAutomation><Target/></TempoAutomation>'), "arrangement: tempo automation not read (1)"),
}


@pytest.mark.parametrize("change, remark", REMARKS.values(), ids=REMARKS.keys())
def test_remark_on_what_is_not_compared(tmp_path, change, remark):
    result = compare(tmp_path, ARRANGEMENT_ONLY, changed(tmp_path, ARRANGEMENT_ONLY, change, valid=False))
    assert_equal(result)
    assert f"Remark: {remark}" in result.stdout


def test_every_clip_that_does_not_fit_the_format_is_named(tmp_path):
    song = edited(ARRANGEMENT_ONLY, ("arrangement", [{"clip": "a", "startBeats": start, "lengthBeats": 8} for start in (0, 8)]))

    def change(root):
        first, second = root.iter("Clip")
        first.set("name", "Long")
        first.find("Notes/Note[4]").set("duration", "3")
        second.set("time", "7.5")
    result = compare(tmp_path, song, changed(tmp_path, song, change))
    assert "track 'Bass': the content of clip 'Long' does not fit" in result.stdout
    assert "track 'Bass': the arrangement of clip 'A' does not fit" in result.stdout
    assert "overlaps" in result.stdout


@pytest.mark.parametrize("tempo", [97.5, 133, 666])
def test_rounding_at_the_borders_of_a_clip_in_seconds(tmp_path, tempo):
    """A note on a border belongs to the same side of it when its time has only six decimals."""
    notes = [{"beat": beat, "pitch": 60 + beat, "duration": 0.5} for beat in range(8)]
    for low, high in ((0, 3), (1, 4), (2, 7), (3, 6)):
        song = edited(FOUR, ("tempo", tempo), ("clips.0.notes", notes),
                      ("clips.0.loop", {"enabled": True, "startBeats": low, "lengthBeats": high - low}))

        def in_seconds(root):
            for clip in root.iter("Clip"):
                clip.set("contentTimeUnit", "seconds")
                for name in ("playStart", "loopStart", "loopEnd"):
                    clip.set(name, repr(float(clip.get(name)) * 60 / tempo))
                for note in clip.iter("Note"):
                    for name in ("time", "duration"):
                        note.set(name, f"{float(note.get(name)) * 60 / tempo:.6f}")
        assert_equal(compare(tmp_path, song, changed(tmp_path, song, in_seconds)))


# Hand-written file in the shape of a Bitwig export

@pytest.fixture
def export(tmp_path):
    return pack(tmp_path / "export.dawproject", (EXPORT / "project.xml").read_text("utf-8"))


def expected_export():
    return json.loads((EXPORT / "song.json").read_text("utf-8"))


def test_export_matches_with_remarks(tmp_path, export):
    result = compare(tmp_path, expected_export(), export)
    assert_equal(result)
    printed = (result.stdout + result.stderr).lower()
    for remark in ("band", "unused", "master", "audio", "automation", "example synth"):
        assert remark in printed, remark


@pytest.mark.parametrize("path, value", [
    ("clips.1.notes.0.pitch", 37),  # sounds from a clip that starts inside its loop
    ("clips.2.notes.1.beat", 5),  # clip placed in seconds, content in beats
    ("clips.2.notes.2.beat", 11),  # content in seconds
    ("tracks.0.pan", 0),  # track inside a group
])
def test_export_difference_is_found(tmp_path, export, path, value):
    assert_different(compare(tmp_path, edited(expected_export(), (path, value)), export))


def test_export_inspects_as_a_song(tmp_path, export):
    result = run("inspect", "--json", export)
    assert result.returncode == 0, result.stderr
    song = json.loads(result.stdout)
    bass = next(track for track in song["tracks"] if track["name"] == "Bass")
    assert bass["volumeDb"] == pytest.approx(-6, abs=0.01)
    assert bass["pan"] == pytest.approx(-0.5)
    assert_equal(compare(tmp_path, song, export))
    assert_equal(compare(tmp_path, song, write(tmp_path, song, "again")))


def test_silent_track_volume_is_readable(tmp_path):
    xml = (EXPORT / "project.xml").read_text("utf-8").replace('value="0.501187" id="bassVol"', 'value="0.000000" id="bassVol"')
    file = pack(tmp_path / "silent.dawproject", xml)
    result = run("inspect", "--json", file)
    assert result.returncode == 0, result.stderr
    bass = next(track for track in json.loads(result.stdout)["tracks"] if track["name"] == "Bass")
    assert bass["volumeDb"] == -120


# Trimmed export from Bitwig 6.1.10

GAIN = '<RealPoint value="1.000000" interpolation="linear" time="0.000000"/>'


def recorded(folder, *replacements):
    """Pack the export, with text of its project.xml replaced."""
    project = (RECORDED / "project.xml").read_text("utf-8")
    for old, new in replacements:
        assert old in project
        project = project.replace(old, new)
    return pack(folder / "recorded.dawproject", project, (RECORDED / "metadata.xml").read_text("utf-8"))


def recorded_song():
    return json.loads((RECORDED / "song.json").read_text("utf-8"))


def test_recorded_export_differs_only_by_its_overrun(tmp_path):
    result = compare(tmp_path, recorded_song(), recorded(tmp_path))
    assert result.returncode == 1
    assert result.stdout.splitlines() == [
        "arrangement.Kick: 1 note after the end of the song (beat 32), a recording overrun?",
        "arrangement.Bass: 2 notes after the end of the song (beat 32), a recording overrun?",
        "2 differences",
        "Remark: the file has no title",
        "Remark: master track 'Master' is not part of the song: volume 0.0 dB, pan 0.0, muted",
        "Remark: devices not read: 'v8 Kick' on 'Kick', 'Polymer' on 'Bass'",
        "Remark: tracks without note clips that are not in the song: 'Inst 1', 'FX 1'",
        "Remark: scenes without note clips that are not in the song: 'Scene 3', 'Scene 4'",
    ]


def test_recorded_export_without_overrun_is_equal(tmp_path):
    assert_equal(compare(tmp_path, recorded_song(), recorded(tmp_path, ('duration="33.62282466888428"', 'duration="32.0"'))))


def test_extra_notes_before_the_end_are_listed_one_by_one(tmp_path):
    song = edited(recorded_song(), ("clips.0.notes.1", MISSING))
    result = compare(tmp_path, song, recorded(tmp_path))
    assert "arrangement.Kick: note pitch 36 channel 0 at beat 2.5 is not in the song" in result.stdout
    assert "arrangement.Kick: note pitch 36 channel 0 at beat 32 is not in the song" in result.stdout
    assert "arrangement.Bass: 2 notes after the end" in result.stdout


def test_recorded_launcher_clip_is_as_long_as_its_loop(tmp_path):
    song = json.loads(run("inspect", "--json", recorded(tmp_path)).stdout)
    assert {clip["name"]: clip["lengthBeats"] for clip in song["clips"]} == {"Kick Verse": 4, "Bass Verse": 8}
    result = compare(tmp_path, edited(recorded_song(), ("clips.0.loop", {"lengthBeats": 3})), recorded(tmp_path))
    assert "scenes['Verse'].Kick.loop.lengthBeats: is 4.0, expected 3" in result.stdout


@pytest.mark.parametrize("old, new, remark", [
    (GAIN, GAIN.replace("1.000000", "0.500000"), "note expressions"),
    (GAIN, GAIN + GAIN.replace("1.000000", "0.999000"), "note expressions"),
    ('expression="gain"', 'expression="pan"', "note expressions"),
    ('rel="0.787402"', 'rel="0.779528"', "release velocities"),
])
def test_values_that_are_not_the_default_are_one_remark_per_track(tmp_path, old, new, remark):
    result = compare(tmp_path, recorded_song(), recorded(tmp_path, (old, new)))
    lines = [line for line in result.stdout.splitlines() if remark in line]
    assert lines == [f"Remark: track 'Kick': {remark} not read (4, in clip 'Kick Verse')",
                     f"Remark: track 'Bass': {remark} not read (12, in clip 'Bass Verse')"]


def test_overlapping_notes_of_an_export_are_read_with_a_remark(tmp_path):
    file = recorded(tmp_path, ('time="0.000000" duration="1.500000" channel="0" key="45"',
                               'time="0.000000" duration="1.750000" channel="0" key="45"'))
    result = run("inspect", "--json", file)
    assert result.returncode == 0
    bass = next(clip for clip in json.loads(result.stdout)["clips"] if clip["name"] == "Bass Verse")
    assert len(bass["notes"]) == 6 and bass["notes"][0]["duration"] == 1.75
    assert "track 'Bass': the content of clip 'Bass Verse' does not fit the song format" in result.stderr


# Bad files

def test_bad_files_are_refused(tmp_path):
    text = tmp_path / "text.dawproject"
    text.write_text("not a zip")
    empty = tmp_path / "empty.dawproject"
    with zipfile.ZipFile(empty, "w") as archive:
        archive.writestr("readme.txt", "no project")
    broken = pack(tmp_path / "broken.dawproject", "<Project>")
    other = pack(tmp_path / "other.dawproject", "<Other/>")
    entity = pack(tmp_path / "entity.dawproject", '<!DOCTYPE Project [<!ENTITY a "b">]><Project>&a;</Project>')
    song = save(tmp_path / "song.json", SONG)
    for file in (text, empty, broken, other, entity, tmp_path / "none.dawproject"):
        for command in (("inspect", file), ("inspect", "--json", file), ("compare", song, file)):
            result = run(*command)
            assert result.returncode == 2, command
            assert result.stderr and not result.stdout, command


def test_compare_refuses_a_bad_song(tmp_path):
    result = compare(tmp_path, edited(BASE, ("tempo", 0)), write(tmp_path, BASE))
    assert result.returncode == 2
    assert "tempo" in result.stderr


@pytest.mark.parametrize("args", [(), ("remix",), ("write", "only-one.json")])
def test_wrong_usage(args):
    result = run(*args)
    assert result.returncode == 2 and result.stderr
