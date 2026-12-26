#!/usr/bin/env python3
"""Write, inspect and compare DAWproject files. The song format is in references/song-format.md."""

import argparse
import io
import json
import math
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
import zlib
from collections import Counter
from pathlib import Path

BEAT_TOLERANCE = 0.002
TEMPO_TOLERANCE = 0.01
VELOCITY_TOLERANCE = 1
VOLUME_TOLERANCE = 0.1
PAN_TOLERANCE = 0.01
DEFAULT_RELEASE = 100 / 127  # what Bitwig gives every note
UNTITLED = "Untitled"  # stands in for the empty title of a file
EPSILON = 1e-6  # allowed rounding in beats; Bitwig writes note times with six decimals
MAX_GRID_STEPS = 16384
MAX_XML_BYTES = 64 * 1024 * 1024
MAX_REPEATED_NOTES = 1_000_000
UNSTORABLE = {"timbre": 0, "pan": 0, "gainDb": 0, "muted": False}


class SongError(ValueError):
    """A song description or DAWproject file that cannot be used."""


def _differs(actual, expected, tolerance):
    return abs(actual - expected) > tolerance + 1e-9


# --- Song description -------------------------------------------------------

def _text(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 120:
        return "must be text of 1 to 120 characters"
    if re.search("[^\t\n\r\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]", value):
        return "contains a control character that XML cannot store"


def _ident(value):
    if not isinstance(value, str) or not value:
        return "must be text"


def _flag(value):
    if not isinstance(value, bool):
        return "must be true or false"


def _matching(pattern, description):
    def check(value):
        if not isinstance(value, str) or not re.fullmatch(pattern, value):
            return f"must be {description}, got {value!r}"
    return check


def _number(low, high=1_000_000_000, *, whole=False, above=False):
    limits = f"{'whole ' if whole else ''}number {f'above {low} and up' if above else f'from {low}'} to {high}"

    def check(value):
        valid = isinstance(value, int if whole else (int, float)) and not isinstance(value, bool)
        if not valid or not low <= value <= high or (above and value == low):
            return f"must be a {limits}, got {value!r}"
    return check


REQUIRED = object()
OPTIONAL = object()
_COLOR = _matching(r"#[0-9a-fA-F]{6}", "a #RRGGBB color")

NOTE = {
    "beat": (_number(0), REQUIRED),
    "pitch": (_number(0, 127, whole=True), REQUIRED),
    "duration": (_number(0, above=True), REQUIRED),
    "velocity": (_number(1, 127, whole=True), 100),
    "channel": (_number(0, 15, whole=True), 0),
    "timbre": (_number(-1, 1), 0),
    "pan": (_number(-1, 1), 0),
    "gainDb": (_number(-100, 18), 0),
    "muted": (_flag, False),
}
LOOP = {
    "enabled": (_flag, True),
    "startBeats": (_number(0, 512), 0),
    "lengthBeats": (_number(0, 512, above=True), OPTIONAL),
}
SONG = {
    "format": (lambda v: None if type(v) is int and v == 1 else f"must be 1, got {v!r}", REQUIRED),
    "title": (_text, REQUIRED),
    "tempo": (_number(20, 666), REQUIRED),
    "timeSignature": (_matching(r"[1-9][0-9]?/(1|2|4|8|16|32)", "like 4/4 or 7/8"), "4/4"),
    "tracks": ([{
        "name": (_text, REQUIRED),
        "kind": (_matching("instrument|audio", "instrument or audio"), "instrument"),
        "color": (_COLOR, OPTIONAL),
        "volumeDb": (_number(-120, 6), 0),
        "pan": (_number(-1, 1), 0),
        "mute": (_flag, False),
        "device": (_text, OPTIONAL),
    }], REQUIRED),
    "clips": ([{
        "id": (_ident, REQUIRED),
        "track": (_ident, REQUIRED),
        "name": (_text, REQUIRED),
        "lengthBeats": (_number(0, 512, above=True), REQUIRED),
        "loop": (LOOP, {}),
        "color": (_COLOR, OPTIONAL),
        "stepsPerBeat": (_number(1, 960, whole=True), 4),
        "notes": ([NOTE], REQUIRED),
    }], []),
    "scenes": ([{"name": (_text, REQUIRED), "clips": ([_ident], REQUIRED)}], []),
    "arrangement": ([{
        "clip": (_ident, REQUIRED),
        "startBeats": (_number(0), REQUIRED),
        "lengthBeats": (_number(0, above=True), REQUIRED),
    }], []),
    "markers": ([{"name": (_text, REQUIRED), "positionBeats": (_number(0), REQUIRED)}], []),
}


def _fill(value, rule, path, errors):
    """Return a copy of value with defaults filled in; append what breaks the rule to errors."""
    if isinstance(rule, dict):
        if not isinstance(value, dict):
            errors.append(f"{path or 'song'}: must be an object")
            return value
        prefix = f"{path}." if path else ""
        errors += [f"{prefix}{name}: unknown field" for name in value if name not in rule]
        result = {}
        for name, (field_rule, default) in rule.items():
            if name in value:
                result[name] = _fill(value[name], field_rule, prefix + name, errors)
            elif default is REQUIRED:
                errors.append(f"{prefix}{name}: is required")
            elif default is not OPTIONAL:
                result[name] = _fill(default, field_rule, prefix + name, errors)
        return result
    if isinstance(rule, list):
        if not isinstance(value, list):
            errors.append(f"{path}: must be a list")
            return value
        return [_fill(item, rule[0], f"{path}[{i}]", errors) for i, item in enumerate(value)]
    if problem := rule(value):
        errors.append(f"{path}: {problem}")
    return value


def _index(items, key, path, errors):
    """Map each item's key to the item; report duplicates."""
    found = {}
    for i, item in enumerate(items):
        if item[key] in found:
            errors.append(f"{path}[{i}].{key}: {item[key]!r} is used twice")
        found[item[key]] = item
    return found


def _on_grid(beat, steps):
    return not _differs(round(beat * steps) / steps, beat, EPSILON)


def _check(song):
    """Return the song with defaults filled in, and a list naming every bad field."""
    errors = []
    song = _fill(song, SONG, "", errors)
    if errors:
        return song, errors
    if not song["tracks"]:
        errors.append("tracks: needs at least one track")
    tracks = _index(song["tracks"], "name", "tracks", errors)
    clips = _index(song["clips"], "id", "clips", errors)
    _index(song["scenes"], "name", "scenes", errors)

    for i, clip in enumerate(song["clips"]):
        clip["loop"].setdefault("lengthBeats", clip["lengthBeats"])
        track = tracks.get(clip["track"])
        if track is None or track["kind"] != "instrument":
            errors.append(f"clips[{i}].track: {clip['track']!r} is not an instrument track")
        steps = clip["stepsPerBeat"]
        # The bridge counts to the end of the loop even if the loop is off.
        end = max(clip["lengthBeats"], clip["loop"]["startBeats"] + clip["loop"]["lengthBeats"])
        if end * steps > MAX_GRID_STEPS + EPSILON:
            errors.append(f"clips[{i}].stepsPerBeat: {end:.9g} beats (the later of clip end and loop end) "
                          f"x stepsPerBeat is over {MAX_GRID_STEPS}")
        voices = {}
        for n, note in enumerate(clip["notes"]):
            voices.setdefault((note["pitch"], note["channel"]), []).append((note["beat"], n))
            if not _on_grid(note["beat"], steps):
                errors.append(f"clips[{i}].notes[{n}].beat: {note['beat']} is not on the grid of {steps} steps per beat")
            end = note["beat"] + note["duration"]
            if end > clip["lengthBeats"] and _differs(end, clip["lengthBeats"], EPSILON):
                errors.append(f"clips[{i}].notes[{n}].duration: the note ends at beat {end:.9g}, "
                              f"after the clip's lengthBeats of {clip['lengthBeats']:.9g}")
        for (pitch, channel), voice in voices.items():
            voice.sort()
            for (beat, n), (following, other) in zip(voice, voice[1:]):
                end = beat + clip["notes"][n]["duration"]
                if round(beat * steps) == round(following * steps):
                    errors.append(f"clips[{i}].notes[{other}].beat: same beat, pitch and channel as notes[{n}]")
                elif end > following and _differs(end, following, EPSILON):
                    errors.append(f"clips[{i}].notes[{n}].duration: the note ends at beat {end:.9g}, after notes[{other}] "
                                  f"starts at beat {following:.9g} with the same pitch {pitch} and channel {channel}")

    homes = {}
    for i, scene in enumerate(song["scenes"]):
        used = set()
        for n, clip_id in enumerate(scene["clips"]):
            path = f"scenes[{i}].clips[{n}]"
            if clip_id not in clips:
                errors.append(f"{path}: no clip has the id {clip_id!r}")
                continue
            track = clips[clip_id]["track"]
            if clip_id in homes:
                errors.append(f"{path}: {clip_id!r} is already in scenes[{homes[clip_id]}]")
            elif track in used:
                errors.append(f"{path}: track {track!r} already has a clip in this scene")
            homes.setdefault(clip_id, i)
            used.add(track)

    regions = {}
    for i, entry in enumerate(song["arrangement"]):
        if entry["clip"] not in clips:
            errors.append(f"arrangement[{i}].clip: no clip has the id {entry['clip']!r}")
        else:
            regions.setdefault(clips[entry["clip"]]["track"], []).append(
                (entry["startBeats"], entry["startBeats"] + entry["lengthBeats"], i))
    for spans in regions.values():
        spans.sort()
        for (_, end, before), (start, _, i) in zip(spans, spans[1:]):
            if start < end - EPSILON:
                errors.append(f"arrangement[{i}].startBeats: overlaps arrangement[{before}] on the same track")
    return song, errors


def load_song(path):
    """Read a song.json and fill in defaults. Raise SongError if it breaks the format."""
    try:
        song = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (ValueError, RecursionError) as error:
        raise SongError(f"{path}: not valid JSON: {error}") from None
    song, errors = _check(song)
    if errors:
        more = [f"... and {len(errors) - 20} more"] if len(errors) > 20 else []
        raise SongError("\n".join(errors[:20] + more))
    return song


def _unstorable_notes(song):
    return [
        f"clips[{i}].notes[{n}].{field}: cannot be stored in a DAWproject file by this version"
        for i, clip in enumerate(song["clips"]) for n, note in enumerate(clip["notes"])
        for field, default in UNSTORABLE.items() if note.get(field, default) != default
    ]


def _sounding(clip, length):
    """List (beat, duration, note) for what is heard when the clip plays for length beats."""
    loop = clip["loop"]
    if loop["enabled"]:
        low, high = loop["startBeats"], loop["startBeats"] + loop["lengthBeats"]
    else:
        low, high = 0, clip["lengthBeats"]
    first = [n for n in clip["notes"] if n["beat"] < high - EPSILON]
    passes = [(0, first)]
    looped = [n for n in first if n["beat"] >= low - EPSILON]
    if loop["enabled"] and looped and length > high:
        repeats = math.ceil((length - high) / loop["lengthBeats"] - EPSILON)
        if repeats * len(looped) > MAX_REPEATED_NOTES:
            raise SongError(f"clip {clip['name']!r}: its loop repeats too often to compare")
        passes += [(high - low + i * loop["lengthBeats"], looped) for i in range(repeats)]
    result = []
    for offset, notes in passes:
        for note in notes:
            beat = max(0, note["beat"] + offset)
            left = length - beat
            # A sliver at the cut is rounding, not a note.
            if left > EPSILON and (note["duration"] <= left or left > BEAT_TOLERANCE):
                result.append((beat, min(note["duration"], left), note))
    return result


# --- Writing ----------------------------------------------------------------

def _decimal(value):
    text = f"{value:.9f}".rstrip("0")
    return text + "0" if text.endswith(".") else text


def _project_xml(song):
    counter = iter(range(sys.maxsize))

    def add(parent, tag, *, identify=True, **attributes):
        element = ET.SubElement(parent, tag, {k: v for k, v in attributes.items() if v is not None})
        if identify:
            element.set("id", f"id{next(counter)}")
        return element

    def add_clip(parent, clip, start, duration):
        loop = clip["loop"]
        bounds = {}
        if loop["enabled"]:
            bounds = {"loopStart": _decimal(loop["startBeats"]),
                      "loopEnd": _decimal(loop["startBeats"] + loop["lengthBeats"])}
        element = add(parent, "Clip", identify=False, time=_decimal(start), duration=_decimal(duration),
                      playStart="0.0", **bounds, name=clip["name"], color=clip.get("color"))
        content = add(element, "Notes")
        for note in clip["notes"]:
            add(content, "Note", identify=False, time=_decimal(note["beat"]), duration=_decimal(note["duration"]),
                channel=str(note["channel"]), key=str(note["pitch"]),
                vel=f"{note['velocity'] / 127:.6f}", rel=f"{DEFAULT_RELEASE:.6f}")

    project = ET.Element("Project", version="1.0")
    add(project, "Application", identify=False, name="hermes-bitwig", version="0.1")
    transport = add(project, "Transport", identify=False)
    add(transport, "Tempo", max="666.000000", min="20.000000", unit="bpm", value=_decimal(song["tempo"]), name="Tempo")
    numerator, denominator = song["timeSignature"].split("/")
    add(transport, "TimeSignature", denominator=denominator, numerator=numerator)

    # Bitwig lists the master track last; the others route into its channel.
    structure = add(project, "Structure", identify=False)
    track_ids = {}
    channels = []
    master = {"name": "Master", "volumeDb": 0, "pan": 0, "mute": False}
    for track in [*song["tracks"], master]:
        is_master = track is master
        content = "audio notes" if is_master else "notes" if track["kind"] == "instrument" else "audio"
        element = add(structure, "Track", contentType=content, loaded="true", name=track["name"], color=track.get("color"))
        channel = add(element, "Channel", audioChannels="2", role="master" if is_master else "regular", solo="false")
        add(channel, "Mute", value="true" if track["mute"] else "false", name="Mute")
        add(channel, "Pan", max="1.000000", min="0.000000", unit="normalized",
            value=_decimal((track["pan"] + 1) / 2), name="Pan")
        add(channel, "Volume", max="2.000000", min="0.000000", unit="linear",
            value=_decimal(10 ** (track["volumeDb"] / 20)), name="Volume")
        channels.append(channel)
        track_ids[None if is_master else track["name"]] = element.get("id")
    for channel in channels[:-1]:
        channel.set("destination", channels[-1].get("id"))

    clips = {clip["id"]: clip for clip in song["clips"]}
    arrangement = add(project, "Arrangement")
    lanes = add(arrangement, "Lanes", timeUnit="beats")
    for name, track_id in track_ids.items():
        timeline = add(add(lanes, "Lanes", track=track_id), "Clips")
        entries = [e for e in song["arrangement"] if clips[e["clip"]]["track"] == name]
        for entry in sorted(entries, key=lambda e: e["startBeats"]):
            add_clip(timeline, clips[entry["clip"]], entry["startBeats"], entry["lengthBeats"])
    if song["markers"]:
        markers = add(arrangement, "Markers")
        for marker in sorted(song["markers"], key=lambda m: m["positionBeats"]):
            add(markers, "Marker", identify=False, time=_decimal(marker["positionBeats"]), name=marker["name"])

    scenes = add(project, "Scenes", identify=False)
    for scene in song["scenes"]:
        slots = add(add(scenes, "Scene", name=scene["name"]), "Lanes")
        by_track = {clips[clip_id]["track"]: clips[clip_id] for clip_id in scene["clips"]}
        for name, track_id in track_ids.items():
            slot = add(slots, "ClipSlot", hasStop="true", track=track_id)
            if name in by_track:
                add_clip(slot, by_track[name], 0, by_track[name]["lengthBeats"])
    return project


def _xml_bytes(root):
    ET.indent(root)
    return b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n' + ET.tostring(root, encoding="utf-8") + b"\n"


def write_song(song, path):
    """Write a song from load_song to a new DAWproject file. Never replaces an existing file."""
    path = Path(path)
    if problems := _unstorable_notes(song):
        raise SongError("\n".join(problems[:20]))

    metadata = ET.Element("MetaData")
    ET.SubElement(metadata, "Title").text = song["title"]
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, root in (("metadata.xml", metadata), ("project.xml", _project_xml(song))):
            info = zipfile.ZipInfo(name)  # fixed 1980 date, so equal songs give equal files
            info.create_system = 3
            info.external_attr = 0o644 << 16
            archive.writestr(info, _xml_bytes(root), zipfile.ZIP_DEFLATED)

    stream = open(path, "xb")  # fails if the name is taken
    try:
        with stream:
            stream.write(buffer.getvalue())
    except BaseException:
        path.unlink(missing_ok=True)
        raise


# --- Reading ----------------------------------------------------------------

class _SafeBuilder(ET.TreeBuilder):
    """Stops at a DTD, before any entity in it can be declared or expanded."""

    def doctype(self, name, pubid, system):
        raise SongError("has a document type declaration, which is not allowed")


def _read_xml(archive, name):
    try:
        with archive.open(name) as stream:
            data = stream.read(MAX_XML_BYTES + 1)
        if len(data) > MAX_XML_BYTES:
            raise SongError(f"is larger than {MAX_XML_BYTES // 1024 ** 2} MiB")
        return ET.fromstring(data, ET.XMLParser(target=_SafeBuilder()))
    except KeyError:
        raise SongError(f"{name}: missing from the archive") from None
    except SongError as error:
        raise SongError(f"{name}: {error}") from None
    except (ET.ParseError, LookupError, ValueError, zipfile.BadZipFile, zlib.error, EOFError, RuntimeError) as error:
        raise SongError(f"{name}: cannot be read: {error}") from None


def _attribute(element, name, default=None, convert=float):
    text = element.get(name)
    if text is None:
        if default is None:
            raise SongError(f"project.xml: <{element.tag}> has no {name}")
        return default
    try:
        value = convert(text)
        if math.isfinite(value):
            return value
    except (ValueError, OverflowError):
        pass
    raise SongError(f"project.xml: <{element.tag}> {name}: {text!r} is not a usable number")


def _boolean(element, name, default):
    text = element.get(name)
    if text is None:
        return default
    if text.strip() not in ("true", "1", "false", "0"):
        raise SongError(f"project.xml: <{element.tag}> {name}: {text!r} is not true or false")
    return text.strip() in ("true", "1")


def _is(element, name, value):
    return element is not None and element.get(name) == value


def _name(element, fallback):
    name = element.get("name", "")
    return name if name.strip() else fallback


def _count(number, noun):
    return f"{number} {noun}{'' if number == 1 else 's'}"


def _clip_names(names):
    return f"clip{'' if len(names) == 1 else 's'} {', '.join(map(repr, names))}"


def _is_default_gain(element):
    """Tell if this is the gain expression of 0 dB that Bitwig writes for every note."""
    points = element.findall("RealPoint")
    return (_is(element, "unit", "linear") and _is(element.find("Target"), "expression", "gain")
            and 0 < len(points) == len(element) - 1
            and all(not _differs(_attribute(point, "value"), 1, EPSILON) for point in points))


_NAMED = {"id", "name", "color", "comment"}
KNOWN_ATTRIBUTES = {
    "Track": _NAMED | {"contentType", "loaded"},
    "Channel": _NAMED | {"audioChannels", "destination", "role", "solo"},
    "Clip": _NAMED | {"time", "duration", "contentTimeUnit", "playStart", "playStop", "loopStart", "loopEnd",
                      "fadeTimeUnit", "fadeInTime", "fadeOutTime", "reference", "enable"},
    "Note": {"time", "duration", "channel", "key", "vel", "rel"},
}
LANE_NAMES = {"Points": "automation or expression lanes", "TempoAutomation": "tempo automation",
              "TimeSignatureAutomation": "time signature automation"}


class _Reader:
    """Turns project.xml into a song. Everything it leaves out becomes a remark or a problem.

    Reads the clip forms found in exports from Bitwig 5 and 6.1.10. Notes in other forms the format allows
    (a reference to another clip's content, nested Clips, Warps, notes directly on a lane) are problems.

    Many methods take a place: (track or other location, clip name, position of the clip). The last two are
    empty for what is not in a clip.
    """

    def __init__(self, project):
        self.project = project
        self.tempo = 120.0
        self.remarks = []
        self.problems = []  # (track name, whether it is about notes, text): differences if the song has the track
        self.grouped = {}  # (track or other location, text) -> how often per clip name
        self.devices = []
        self.ids = {element.get("id"): element for element in project.iter() if element.get("id")}
        self.track_names = {}  # XML id -> name, for all tracks
        self.tracks = {}  # XML id -> track, for tracks that are part of the song
        self.clips = []
        self.arrangement = []
        self.markers = []

    def read(self, title):
        if not title.strip():
            title = UNTITLED
            self.remarks.append("the file has no title")
        song = {"format": 1, "title": title, **self.transport()}
        for element in self.project.iterfind("Structure/*"):
            if element.tag == "Track":
                self.track(element)
            else:
                self.remarks.append(f"{element.tag} {element.get('name', '')!r} outside the tracks not read")
        scenes = self.scenes()
        for element in self.project.iterfind("Arrangement/*"):
            self.timeline(element, None, "beats")
        self.arrangement.sort(key=lambda e: e["startBeats"])
        self.markers.sort(key=lambda m: m["positionBeats"])
        song |= {"tracks": list(self.tracks.values()), "clips": self.clips, "scenes": scenes,
                 "arrangement": self.arrangement, "markers": self.markers}
        if self.devices:
            self.remarks.append(f"devices not read: {', '.join(self.devices)}")
        for (where, text), clips in self.grouped.items():
            names = [name for name in clips if name]
            self.remarks.append(f"{where}: {text} ({clips.total()}{', in ' + _clip_names(names) if names else ''})")
        self.misfits(song)
        return song, self.remarks, self.problems

    def remark(self, place, text, number=1):
        """Count a remark. All of one track with the same text become one line."""
        where, clip, _ = place
        self.grouped.setdefault((where, text), Counter())[clip] += number

    def misfits(self, song):
        """Remark on what breaks the song format: one line per track for clips, and one for arrangement entries."""
        clips = {clip["id"]: clip for clip in self.clips}
        found = {}
        for error in _check(song)[1]:
            if match := re.match(r"(clips|arrangement)\[(\d+)\]", error):
                item = song[match[1]][int(match[2])]
                clip = clips[item["clip"]] if "clip" in item else item
                kind = "arrangement" if "clip" in item else "content"
                found.setdefault((clip["track"], kind), {}).setdefault(clip["name"], error)
            else:
                self.remarks.append(f"the content does not fit the song format: {error}")
        for (track, kind), errors in found.items():
            self.remarks.append(f"track {track!r}: the {kind} of {_clip_names(errors)} does not fit the song format, "
                                f"for example: {next(iter(errors.values()))}")

    def transport(self):
        tempo = self.project.find("Transport/Tempo")
        signature = self.project.find("Transport/TimeSignature")
        if tempo is None or tempo.get("value") is None:
            self.remarks.append("the file has no tempo; 120 is assumed")
        else:
            self.tempo = _attribute(tempo, "value")
        if signature is None:
            self.remarks.append("the file has no time signature; 4/4 is assumed")
        parts = [4, 4] if signature is None else [
            _attribute(signature, name, convert=int) for name in ("numerator", "denominator")]
        return {"tempo": round(self.tempo, 6), "timeSignature": f"{parts[0]}/{parts[1]}"}

    def beats(self, value, unit):
        return round(value * self.tempo / 60 if unit == "seconds" else value, 9)

    def levels(self, channel, where):
        levels = {"volumeDb": 0, "pan": 0, "mute": False}
        mute, volume, pan = (None if channel is None else channel.find(tag) for tag in ("Mute", "Volume", "Pan"))
        assumed = []
        if mute is not None and mute.get("value") is not None:
            levels["mute"] = _boolean(mute, "value", False)
        else:
            assumed.append("not muted")
        if volume is not None and volume.get("value") is not None and volume.get("unit", "linear") in ("linear", "decibel"):
            value = _attribute(volume, "value")
            if volume.get("unit") != "decibel":
                value = 20 * math.log10(value) if value > 0 else -120
            # Bitwig's fader ends at a factor of 2, which is 6.02 dB.
            levels["volumeDb"] = 6 if 6 < value < 6.03 else max(-120, round(value, 4))
        else:
            assumed.append("volume 0 dB")
        low, high = (0.0, 0.0) if pan is None else (_attribute(pan, "min", 0.0), _attribute(pan, "max", 1.0))
        if high > low and pan.get("value") is not None:
            levels["pan"] = round(2 * (_attribute(pan, "value") - low) / (high - low) - 1, 6)
        else:
            assumed.append("pan 0")
        if assumed:
            self.remarks.append(f"{where}: levels missing or in an unknown unit; {', '.join(assumed)} assumed")
        return levels

    def track(self, element, group=None):
        channel = element.find("Channel")
        content = element.get("contentType", "").split()
        children = element.findall("Track")
        name = element.get("name", "")
        is_master = _is(channel, "role", "master")
        track_id = element.get("id") or f"unnamed {len(self.track_names)}"
        in_song = not (is_master or children or "tracks" in content)
        if in_song:
            name = self.name(element, "track", {t["name"] for t in self.tracks.values()})
        self.track_names[track_id] = name
        where = f"track {name!r}"
        levels = self.levels(channel, where)
        loaded = _boolean(element, "loaded", True)
        if in_song:
            is_audio = bool(content) and "notes" not in content or _is(channel, "role", "effect")
            track = {"name": name, "kind": "audio" if is_audio else "instrument"}
            if re.fullmatch("#[0-9a-fA-F]{6}", element.get("color", "")):
                track["color"] = element.get("color")
            self.tracks[track_id] = track | levels
            if not loaded:
                self.problems.append((name, False, f"{where} is deactivated"))
        else:
            inside = [repr(track.get("name", "")) for track in element.iter("Track") if track is not element]
            self.remarks.append(
                f"{'master' if is_master else 'group'} {where} is not part of the song: "
                f"volume {levels['volumeDb']} dB, pan {levels['pan']}{', muted' if levels['mute'] else ''}"
                f"{'' if loaded else ', deactivated'}{', holds ' + ', '.join(inside) if inside else ''}")
        self.unknown(element, (where, "", ""))
        if channel is not None:
            self.unknown(channel, (where, "", ""))
            for device in channel.iterfind("Devices/*"):
                self.devices.append(f"{device.get('deviceName') or device.get('name')!r} on {name!r}")
            sends = channel.findall("Sends/Send/Volume")
            if any(_is(send, "unit", "decibel") or _attribute(send, "value", 1.0) > 0 for send in sends):
                self.remarks.append(f"{where}: send levels not read")
            if _boolean(channel, "solo", False):
                self.remarks.append(f"{where}: is soloed")
            output = self.ids.get(channel.get("destination"))
            if channel.get("destination") and output is not group and not _is(output, "role", "master"):
                self.remarks.append(f"{where}: its output goes neither to the master nor to its group")
        for child in children:
            self.track(child, channel)

    def name(self, element, kind, taken):
        """Return the element's name, made up if it has none and numbered if it is taken."""
        wanted = result = _name(element, f"{kind.capitalize()} {len(taken) + 1}")
        number = 1
        while result in taken:
            number += 1
            result = f"{wanted} ({number})"
        if number > 1:
            self.remarks.append(f"another {kind} named {wanted!r} is listed as {result!r}")
        return result

    def where(self, track_id, scene=None):
        if track_id in self.track_names:
            return f"track {self.track_names[track_id]!r}"
        return f"scene {scene['name']!r}" if scene else "arrangement"

    def unknown(self, element, place):
        """Remark on attributes this reader does not know: Bitwig writes some that the schema lacks."""
        for name in sorted(set(element.keys()) - KNOWN_ATTRIBUTES[element.tag]):
            self.remark(place, f"{element.tag} attribute {name!r} not read")

    def holds_notes(self, element):
        """Tell if there are notes in the element or in content it refers to. A dead reference counts as notes."""
        pending, followed = [element], set()
        while pending:
            for inner in pending.pop().iter():
                if inner.tag == "Note":
                    return True
                reference = inner.get("reference")
                if reference is not None and reference not in followed:
                    if reference not in self.ids:
                        return True
                    followed.add(reference)
                    pending.append(self.ids[reference])
        return False

    def leave_out(self, element, track_id, place, text):
        """Report content that is not read: a problem if it holds notes for a track of the song, else a remark."""
        ids = {track_id, *(inner.get("track") for inner in element.iter())}
        names = [track["name"] for key, track in self.tracks.items() if key in ids]
        if names and self.holds_notes(element):
            where, clip, position = place
            full = f"{where}: clip {clip!r} {position}: {text}" if clip else f"{where}: {text}"
            self.problems += [(name, True, full) for name in names]
        else:
            self.remark(place, text)

    def skip(self, element, track_id, place):
        if self.holds_notes(element):
            self.leave_out(element, track_id, place, f"notes in a {element.tag} element not read")
        elif next(element.iter("Audio"), None) is not None:
            self.remark(place, "audio not read")
        else:
            self.remark(place, f"{LANE_NAMES.get(element.tag, f'{element.tag} elements')} not read")

    def notes(self, element, track_id, unit, place):
        """Return the notes in a clip's content, or None if it holds no note timeline."""
        unit = element.get("timeUnit", unit)
        if element.tag not in ("Lanes", "Notes") or element.get("track", track_id) != track_id:
            self.skip(element, element.get("track", track_id), place)
            return None
        if element.tag == "Lanes":
            parts = [self.notes(child, track_id, unit, place) for child in element]
            read = [part for part in parts if part is not None]
            return [note for part in read for note in part] if read or not parts else None
        result = []
        for note in element.iterfind("Note"):
            self.unknown(note, place)
            for child in note:
                if self.holds_notes(child):
                    self.skip(child, track_id, place)
                elif not _is_default_gain(child):
                    self.remark(place, "note expressions not read")
            velocity = _attribute(note, "vel", 100 / 127)
            if note.get("vel") is None:
                self.remark(place, "notes without a velocity, read as 100")
            if _differs(_attribute(note, "rel", DEFAULT_RELEASE), DEFAULT_RELEASE, EPSILON):
                self.remark(place, "release velocities not read")
            result.append({
                "beat": self.beats(_attribute(note, "time"), unit),
                "pitch": _attribute(note, "key", convert=int),
                "velocity": min(127, max(1, round(velocity * 127))),
                "duration": self.beats(_attribute(note, "duration"), unit),
                "channel": _attribute(note, "channel", 0, int),
            })
        return result

    def clip(self, element, track_id, unit, scene):
        """Return (clip, played length), with the clip rewritten to play from beat 0, or None."""
        name = _name(element, "Unnamed clip")
        position = f"in scene {scene['name']!r}" if scene else f"at beat {self.beats(_attribute(element, 'time'), unit):g}"
        place = self.where(track_id, scene), name, position
        if track_id not in self.tracks:
            self.leave_out(element, track_id, place, "clip not read")
            return None
        if not _boolean(element, "enable", True):
            self.remark(place, "deactivated clips left out")
            return None
        if element.get("reference") is not None:
            self.leave_out(element, track_id, place, "content stored elsewhere not read")
            return None
        inner = element.get("contentTimeUnit", unit)
        content, *others = list(element) or [None]
        for other in others:
            self.skip(other, track_id, place)
        if content is None:
            self.remark(place, "clips without content left out")
            return None
        notes = self.notes(content, track_id, inner, place)
        if notes is None:
            return None
        self.unknown(element, place)
        if any(_attribute(element, fade, 0.0) for fade in ("fadeInTime", "fadeOutTime")):
            self.remark(place, "fades not read")

        def inside(attribute, default):
            return self.beats(_attribute(element, attribute, default), inner)

        start = inside("playStart", 0.0)
        low, high = inside("loopStart", 0.0), inside("loopEnd", -1.0)
        looped = high > low + EPSILON and high > start + EPSILON
        if not looped and (element.get("loopStart") or element.get("loopEnd")):
            self.remark(place, "loops without length or ending before the clip starts, read as not looped")
        played = self.beats(_attribute(element, "duration", 0.0), unit)
        if element.get("playStop") is not None:
            span = inside("playStop", None) - start
            if element.get("duration") is None:
                played = span
            elif not looped:
                played = min(played, span)
            if looped:
                self.remark(place, "playStop of looped clips not read")
        if played <= 0:
            self.leave_out(element, track_id, place, "no usable length, left out")
            return None

        # Six decimals of a second can be more than EPSILON beats: put notes rounded off a border back on it.
        slack = max(EPSILON, self.beats(EPSILON, "seconds"))
        for note in notes:
            borders = (start, low, high, start + played)
            note["beat"] = next((b for b in borders if abs(note["beat"] - b) <= slack), note["beat"])

        def moved(source, offset):
            return [n | {"beat": round(max(0, n["beat"] + offset), 9)} for n in source]

        total = len(notes)
        if looped and start > low + EPSILON:
            # Playback starts inside the loop: list the first, partial pass, then the loop.
            self.remark(place, "clips starting inside their loop, first pass written out before the loop")
            loop_start, length = high - start, high - start + high - low
            kept = [n for n in notes if low - EPSILON <= n["beat"] < high - EPSILON]
            notes = moved([n for n in kept if n["beat"] >= start - EPSILON], -start) + moved(kept, loop_start - low)
        else:
            # Bitwig 6.1.10 gives every looped launcher clip a duration of 4 beats; the loop end is its length.
            loop_start, length = low - start, high - start if looped else played
            kept = [n for n in notes if n["beat"] >= start - EPSILON]
            notes = moved(kept, -start)
        if looped:  # a note may lie or end behind the loop
            ends = [n["beat"] + n["duration"] for n in notes]
            length = max([length, *(end for end in ends if end > length + slack)])
        length = round(length, 9)
        loop = {"enabled": looped, "startBeats": round(max(0, loop_start), 9) if looped else 0,
                "lengthBeats": round(high - low, 9) if looped else length}
        if hidden := total - len(kept):
            self.remark(place, "notes outside the playable range not read", hidden)
        clip = {"id": "", "track": self.tracks[track_id]["name"], "name": name, "lengthBeats": length, "loop": loop}
        if re.fullmatch("#[0-9a-fA-F]{6}", element.get("color", "")):
            clip["color"] = element.get("color")
        end = max(length, loop["startBeats"] + loop["lengthBeats"])
        return clip | {"stepsPerBeat": self.grid(notes, end), "notes": notes}, played

    @staticmethod
    def grid(notes, end):
        """Find the stepsPerBeat that holds every note start, or as many as possible."""
        finest = max(1, min(960, int(MAX_GRID_STEPS / end)))
        best, fewest = finest, len(notes) + 1
        for steps in (4, *range(1, finest + 1)):
            off = sum(not _on_grid(n["beat"], steps) for n in notes)
            if off < fewest and steps <= finest:
                best, fewest = steps, off
            if not fewest:
                break
        return best

    def add_clip(self, clip):
        self.clips.append(clip | {"id": f"clip-{len(self.clips) + 1}"})
        return self.clips[-1]["id"]

    def scenes(self):
        result = []
        for element in self.project.iterfind("Scenes/Scene"):
            result.append({"name": self.name(element, "scene", {scene["name"] for scene in result}), "clips": []})
            for child in element:
                self.timeline(child, None, "beats", result[-1])
        return result

    def timeline(self, element, track_id, unit, scene=None):
        track_id, unit = element.get("track", track_id), element.get("timeUnit", unit)
        if element.tag == "Lanes":
            for child in element:
                self.timeline(child, track_id, unit, scene)
        elif element.tag == "ClipSlot" and scene is not None:
            for clip in element.iterfind("Clip"):
                if found := self.clip(clip, track_id, unit, scene):
                    if any(c["track"] == found[0]["track"] and c["id"] in scene["clips"] for c in self.clips):
                        place = self.where(track_id), found[0]["name"], f"in scene {scene['name']!r}"
                        self.leave_out(clip, track_id, place, "second clip in its slot, left out")
                    else:
                        scene["clips"].append(self.add_clip(found[0]))
        elif element.tag == "Markers" and scene is None:
            for marker in element.iterfind("Marker"):
                name = _name(marker, f"Marker {len(self.markers) + 1}")
                self.markers.append({"name": name, "positionBeats": self.beats(_attribute(marker, "time"), unit)})
        elif element.tag == "Clips" and scene is None:
            for child in element.iterfind("Clip"):
                if found := self.clip(child, track_id, unit, None):
                    clip, played = found
                    known = (c["id"] for c in self.clips if c | {"id": ""} == clip)
                    clip_id = next(known, None) or self.add_clip(clip)
                    start = self.beats(_attribute(child, "time"), unit)
                    self.arrangement.append({"clip": clip_id, "startBeats": start, "lengthBeats": played})
        else:
            self.skip(element, track_id, (self.where(track_id, scene), "", ""))


def read_dawproject(path):
    """Read a DAWproject file. Return the song, remarks on what it does not show, and problems.

    A problem is (track name, whether it is about notes, text): something about a track that the song
    cannot show, although it changes what is heard.
    """
    try:
        with zipfile.ZipFile(path) as archive:
            project = _read_xml(archive, "project.xml")
            title = ""
            if "metadata.xml" in archive.namelist():
                title = _read_xml(archive, "metadata.xml").findtext("Title", "")
        if project.tag != "Project":
            raise SongError(f"project.xml: starts with <{project.tag}>, not <Project>")
        return _Reader(project).read(title)
    except zipfile.BadZipFile as error:
        raise SongError(f"{path}: not a DAWproject file: {error}") from None
    except RecursionError:
        raise SongError(f"{path}: project.xml is nested too deeply") from None
    except SongError as error:
        raise SongError(f"{path}: {error}") from None


# --- Comparing --------------------------------------------------------------

def _compare_fields(where, actual, expected, tolerances):
    result = []
    for field, tolerance in tolerances.items():
        have, want = actual[field], expected[field]
        if have != want if tolerance is None else _differs(have, want, tolerance):
            result.append(f"{where}.{field}: is {have!r}, expected {want!r}")
    return result


def _compare_notes(where, actual, expected, song_end=None):
    """Compare lists of (beat, duration, note). Extra notes that all start after song_end become one line."""
    result = []
    left = {}
    for heard in sorted(actual, key=lambda h: h[0]):
        left.setdefault((heard[2]["pitch"], heard[2]["channel"]), []).append(heard)

    def label(beat, note):
        return f"{where}: note pitch {note['pitch']} channel {note['channel']} at beat {beat:.6g}"

    for beat, duration, note in sorted(expected, key=lambda h: h[0]):
        voice = left.get((note["pitch"], note["channel"]), [])
        found = next((i for i, heard in enumerate(voice) if not _differs(heard[0], beat, BEAT_TOLERANCE)), None)
        if found is None:
            result.append(f"{label(beat, note)} is missing")
            continue
        _, length, other = voice.pop(found)
        if _differs(other["velocity"], note["velocity"], VELOCITY_TOLERANCE):
            result.append(f"{label(beat, note)}: velocity is {other['velocity']}, expected {note['velocity']}")
        if _differs(length, duration, BEAT_TOLERANCE):
            result.append(f"{label(beat, note)}: duration is {length:.6g}, expected {duration:.6g}")
    extra = [(beat, note) for voice in left.values() for beat, _, note in voice]
    if extra and song_end is not None and all(beat >= song_end - BEAT_TOLERANCE for beat, _ in extra):
        return result + [f"{where}: {_count(len(extra), 'note')} after the end of the song (beat {song_end:g}), "
                         "a recording overrun?"]
    return result + [f"{label(beat, note)} is not in the song" for beat, note in extra]


def _compare_launcher_clip(where, actual, expected):
    result = _compare_fields(where, actual, expected, {"name": None})
    result += _compare_fields(f"{where}.loop", actual["loop"], expected["loop"], {"enabled": None})
    looped = actual["loop"]["enabled"], expected["loop"]["enabled"]
    if all(looped):  # the loop sets what is heard, not lengthBeats
        result += _compare_fields(f"{where}.loop", actual["loop"], expected["loop"],
                                  {"startBeats": BEAT_TOLERANCE, "lengthBeats": BEAT_TOLERANCE})
    elif not any(looped):  # a file has no place for an inactive loop
        result += _compare_fields(where, actual, expected, {"lengthBeats": BEAT_TOLERANCE})

    def playable(clip):
        loop = clip["loop"]
        end = loop["startBeats"] + loop["lengthBeats"] if loop["enabled"] else clip["lengthBeats"]
        return [(n["beat"], n["duration"], n) for n in clip["notes"] if n["beat"] < end - EPSILON]

    return result + _compare_notes(where, playable(actual), playable(expected))


def _compare_markers(actual, expected):
    result, left = [], list(actual)
    for marker in expected:
        match = next((m for m in left if m["name"] == marker["name"]
                      and not _differs(m["positionBeats"], marker["positionBeats"], BEAT_TOLERANCE)), None)
        if match:
            left.remove(match)
        else:
            result.append(f"markers: {marker['name']!r} at beat {marker['positionBeats']:.6g} is missing")
    return result + [f"markers: {m['name']!r} at beat {m['positionBeats']:.6g} is not in the song" for m in left]


def compare_songs(expected, actual, problems=()):
    """Compare a song from load_song with what read_dawproject returned. Return (differences, remarks)."""
    remarks = []
    if actual["title"] not in (expected["title"], UNTITLED):
        remarks.append(f"the title is {actual['title']!r}, not {expected['title']!r}")
    result = _compare_fields("song", actual, expected, {"tempo": TEMPO_TOLERANCE, "timeSignature": None})

    def extra(kind, holding_clips):
        """Report tracks or scenes that are not in the song, given as {name: whether it holds note clips}."""
        result.extend(f"{kind}s[{name!r}]: holds clips but is not in the song" for name, holds in holding_clips.items() if holds)
        if empty := [repr(name) for name, holds in holding_clips.items() if not holds]:
            remarks.append(f"{kind}s without note clips that are not in the song: {', '.join(empty)}")

    tracks = {track["name"]: track for track in actual["tracks"]}
    for track in expected["tracks"]:
        where = f"tracks[{track['name']!r}]"
        if track["name"] not in tracks:
            result.append(f"{where}: missing")
        else:
            result += _compare_fields(where, tracks[track["name"]], track, {
                "kind": None, "volumeDb": VOLUME_TOLERANCE, "pan": PAN_TOLERANCE, "mute": None})
    known = {track["name"] for track in expected["tracks"]}
    used = {clip["track"] for clip in actual["clips"]} | {name for name, about_notes, _ in problems if about_notes}
    extra("track", {name: name in used for name in tracks if name not in known})
    for name, _, text in problems:
        (result if name in known else remarks).append(text)

    def resolved(song):
        """Return {scene: {track: clip}} and {track: what is heard in the arrangement}."""
        clips = {clip["id"]: clip for clip in song["clips"]}
        heard = {}
        for entry in song["arrangement"]:
            clip = clips[entry["clip"]]
            heard.setdefault(clip["track"], []).extend(
                (entry["startBeats"] + beat, duration, note)
                for beat, duration, note in _sounding(clip, entry["lengthBeats"]))
        return {s["name"]: {clips[i]["track"]: clips[i] for i in s["clips"]} for s in song["scenes"]}, heard

    (have, have_heard), (want, want_heard) = resolved(actual), resolved(expected)
    result += [f"scenes[{name!r}]: missing" for name in want if name not in have]
    extra("scene", {name: bool(have[name]) for name in have if name not in want})
    order = [name for name in have if name in want]
    if order != [name for name in want if name in have]:
        result.append(f"scenes: the order is {', '.join(order)}")
    for name in order:
        for track in dict.fromkeys([*want[name], *have[name]]):
            where = f"scenes[{name!r}].{track}"
            if track not in have[name]:
                result.append(f"{where}: clip {want[name][track]['name']!r} is missing")
            elif track not in want[name]:
                result.append(f"{where}: clip {have[name][track]['name']!r} is not in the song")
            else:
                result += _compare_launcher_clip(where, have[name][track], want[name][track])

    song_end = max((entry["startBeats"] + entry["lengthBeats"] for entry in expected["arrangement"]), default=None)
    for track in dict.fromkeys([*want_heard, *have_heard]):
        result += _compare_notes(f"arrangement.{track}", have_heard.get(track, []), want_heard.get(track, []), song_end)
    return result + _compare_markers(actual["markers"], expected["markers"]), remarks


# --- Command line -----------------------------------------------------------

def _summary(song):
    lines = [f"{song['title']}: {song['tempo']:g} BPM, {song['timeSignature']}", "", "Tracks"]
    for track in song["tracks"]:
        clips = sum(clip["track"] == track["name"] for clip in song["clips"])
        lines.append(f"  {track['name']} ({track['kind']}): {track['volumeDb']:g} dB, pan {track['pan']:g}"
                     f"{', muted' if track['mute'] else ''}, {_count(clips, 'clip')}")
    lines += ["", "Clips"]
    for clip in song["clips"]:
        loop = clip["loop"]
        end = loop["startBeats"] + loop["lengthBeats"]
        loop_text = f"loop {loop['startBeats']:g} to {end:g}" if loop["enabled"] else "no loop"
        lines.append(f"  {clip['id']} {clip['name']!r} on {clip['track']}: {clip['lengthBeats']:g} beats, "
                     f"{loop_text}, {_count(len(clip['notes']), 'note')}")
    lines += ["", "Scenes"]
    lines += [f"  {i}. {scene['name']}: {', '.join(scene['clips']) or 'empty'}" for i, scene in enumerate(song["scenes"], 1)]
    lines += ["", "Arrangement (beats)"]
    lines += [f"  {e['startBeats']:g} to {e['startBeats'] + e['lengthBeats']:g}: {e['clip']}" for e in song["arrangement"]]
    lines += ["", "Markers (beats)"]
    lines += [f"  {marker['positionBeats']:g}: {marker['name']}" for marker in song["markers"]]
    return "\n".join(lines)


def _print_remarks(remarks, stream=None):
    for remark in remarks:
        print(f"Remark: {remark}", file=stream)


def _write(arguments):
    song = load_song(arguments.song)
    write_song(song, arguments.output)
    print(f"Wrote {arguments.output}")
    devices = [f"{track['name']}: {track['device']}" for track in song["tracks"] if "device" in track]
    if devices:
        print("Reminder: write does not store instruments. Add them live after opening the file: " + ", ".join(devices))
    used = {i for scene in song["scenes"] for i in scene["clips"]} | {e["clip"] for e in song["arrangement"]}
    _print_remarks(f"clip {clip['id']!r} is in no scene and no arrangement entry, so it is not in the file"
                   for clip in song["clips"] if clip["id"] not in used)
    return 0


def _inspect(arguments):
    song, remarks, problems = read_dawproject(arguments.file)
    remarks += [text for _, _, text in problems]
    if arguments.json:
        print(json.dumps(song, indent=2, ensure_ascii=False))
        _print_remarks(remarks, sys.stderr)
    else:
        print(_summary(song) + "\n")
        _print_remarks(remarks)
    return 0


def _compare(arguments):
    expected = load_song(arguments.song)
    actual, remarks, problems = read_dawproject(arguments.file)
    differences, more = compare_songs(expected, actual, problems)
    remarks += more
    if fields := _unstorable_notes(expected):
        remarks.append(f"timbre, pan, gainDb and muted of notes are not compared; the song sets {len(fields)} of them")
    for difference in differences:
        print(difference)
    print(_count(len(differences), "difference") if differences else "No differences")
    _print_remarks(remarks)
    return 1 if differences else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)
    command = commands.add_parser("write", help="check a song and write a new DAWproject file")
    command.add_argument("song", help="song.json")
    command.add_argument("output", help="new .dawproject file; must not exist")
    command.set_defaults(run=_write)
    command = commands.add_parser("inspect", help="summarise a DAWproject file")
    command.add_argument("file")
    command.add_argument("--json", action="store_true", help="print the content in the song.json format")
    command.set_defaults(run=_inspect)
    command = commands.add_parser("compare", help="list the differences between a song and a DAWproject file")
    command.add_argument("song", help="song.json")
    command.add_argument("file")
    command.set_defaults(run=_compare)
    arguments = parser.parse_args(argv)
    try:
        return arguments.run(arguments)
    except (SongError, OSError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
