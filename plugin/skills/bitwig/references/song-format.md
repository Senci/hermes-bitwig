# Song description (`song.json`)

One JSON file describes a song for both routes. Clip and note fields have the names, ranges and defaults of the bridge's `bitwig_write_clip`, so a clip goes to the live tools as it is, with `id` and `track` replaced by `trackId` and `slotIndex`. All positions and lengths are in beats (quarter notes), whatever the time signature.

```json
{
  "format": 1,
  "title": "Example",
  "tempo": 120,
  "timeSignature": "4/4",
  "tracks": [
    {"name": "Bass", "kind": "instrument", "color": "#3366CC", "volumeDb": -6, "pan": 0, "mute": false, "device": "Polymer"}
  ],
  "clips": [
    {
      "id": "bass-a", "track": "Bass", "name": "Bass A", "lengthBeats": 4, "stepsPerBeat": 4,
      "notes": [{"beat": 0, "pitch": 36, "velocity": 100, "duration": 0.5, "channel": 0}]
    }
  ],
  "scenes": [{"name": "Verse", "clips": ["bass-a"]}],
  "arrangement": [{"clip": "bass-a", "startBeats": 0, "lengthBeats": 16}],
  "markers": [{"name": "Verse", "positionBeats": 0}]
}
```

## Fields

Unknown fields are errors. Fields without a default are required.

| Object | Field | Values | Default |
|---|---|---|---|
| song | `format` | `1` | |
| | `title` | text, 1 to 120 characters | |
| | `tempo` | 20 to 666 | |
| | `timeSignature` | `n/d`; `d` is 1, 2, 4, 8, 16 or 32 | `4/4` |
| | `tracks` | list, at least one | |
| | `clips`, `scenes`, `arrangement`, `markers` | lists | empty |
| track | `name` | text, 1 to 120 characters, unique | |
| | `kind` | `instrument` or `audio` | `instrument` |
| | `color` | `#RRGGBB` | none |
| | `volumeDb` | -120 to 6 | 0 |
| | `pan` | -1 (left) to 1 (right) | 0 |
| | `mute` | true or false | false |
| | `device` | exact Bitwig browser name of the instrument to add live | none |
| clip | `id` | text, unique | |
| | `track` | name of an instrument track | |
| | `name` | text, 1 to 120 characters | |
| | `lengthBeats` | above 0, up to 512 | |
| | `loop` | `enabled`, `startBeats`, `lengthBeats` | on, from 0, `lengthBeats` long |
| | `color` | `#RRGGBB` | none |
| | `stepsPerBeat` | 1 to 960; `lengthBeats` × `stepsPerBeat` at most 16384 | 4 |
| | `notes` | list | |
| note | `beat` | 0 or more, on the `stepsPerBeat` grid | |
| | `pitch` | 0 to 127 (60 is C3 in Bitwig) | |
| | `duration` | above 0 | |
| | `velocity` | 1 to 127 | 100 |
| | `channel` | 0 to 15 | 0 |
| | `timbre`, `pan` | -1 to 1 | 0 |
| | `gainDb` | -100 to 18 | 0 |
| | `muted` | true or false | false |
| scene | `name` | text, 1 to 120 characters, unique | |
| | `clips` | clip ids, at most one per track | |
| arrangement | `clip` | clip id | |
| | `startBeats` | 0 or more | |
| | `lengthBeats` | above 0; a looped clip repeats to fill it | |
| marker | `name` | text, 1 to 120 characters | |
| | `positionBeats` | 0 or more | |

Further rules:

- Two notes of one clip may not share `beat`, `pitch` and `channel`.
- A note ends before or exactly when the next note of the same `pitch` and `channel` in its clip starts. Bitwig would shorten it to that point.
- A note starts within 0.000001 beats of the grid, so write triplets with six decimals. It ends by the clip's `lengthBeats`.
- A clip plays from beat 0 to the end of its loop and then repeats the loop. With the loop off it plays once.
- Arrangement entries on the same track may not overlap.
- A clip belongs to at most one scene. Its launcher slot is the position of that scene in `scenes`. A clip in no scene exists only in the arrangement.
- The live tools accept at most 750 notes per request. They record only the first eight scenes, in whole beats, and one scene per track in each call. The file route does not have these limits.

## Script

`scripts/dawproject.py` needs Python 3.11 or newer and nothing else.

| Command | Does |
|---|---|
| `dawproject.py write song.json out.dawproject` | Checks the song and writes a new file. Refuses if the output exists |
| `dawproject.py inspect file.dawproject` | Prints a readable summary. With `--json`, prints the content in the format above |
| `dawproject.py compare song.json file.dawproject` | Lists the differences between the song and a file, for example one exported from Bitwig |

Exit codes: 0 success or no difference, 1 differences found, 2 bad input or refused. Results go to standard output, errors to standard error.

## What the file route leaves out

- `device`: `write` does not store instruments and prints a reminder; add them live after opening the file.
- `timbre`, `pan`, `gainDb` and `muted` on notes: `write` refuses a note that sets one of them to something other than its default, because version 0.1 cannot store it.

## What `compare` treats as equal

- Title, track order, ids, colors, devices, the clip `stepsPerBeat`, and the position of a loop that is off (DAWproject cannot store it).
- `lengthBeats` of a launcher clip whose loop is on. Bitwig exports 4 beats for all of them, so the end of the loop is compared instead.
- Beats within 0.002, tempo within 0.01, velocity within 1, volume within 0.1 dB, pan within 0.01.
- In the arrangement, only what sounds: notes per track at their absolute position, cut at the end of their entry. Clip borders, clip names and loops may differ, because Bitwig merges neighbouring regions when it records.
- Notes that start outside a launcher clip's playable range.

Notes in the arrangement after the end of the song's last entry are differences, in one line per track: Bitwig can record a little past the end.

Remarks are not differences and do not change the exit code, but read them. They name tracks and scenes that hold no clips and are not in the song, a different or missing title, the master track, devices, and content the script does not understand (audio, automation, note expressions, release velocities), with one line per track and kind. The gain of 0 dB and the release velocity of 100 that Bitwig writes for every note are not mentioned.
