# Live tools: call sequences

Arguments follow the source of agent-bridge-for-bitwig 2.2.0; unknown fields are refused. "Reported" means measured by the bridge's author on Bitwig 6.1.7, "measured" by this project on 6.1.10 (Linux, Flatpak).

`TRACK_ID` stands for the `id` from `bitwig_tracks` or `bitwig_create_track`. It survives renaming and moving; names may repeat.

## Rules for every call

- One call at a time. The bridge works through a queue while each call's time limit already runs, so parallel calls time out.
- Tell the user not to click in Bitwig while you write: device and clip tools work through the selection.
- Indexes start at 0. The slot index of a clip is the index of its scene.
- Tracks, scenes and devices are checked by name or id. If a check fails, refresh with the matching read tool; do not guess.

## New song live

1. `bitwig_status` `{}`: check `project`, and `audioEngineActive` if you want to play or record.
2. `bitwig_tracks` `{}` and `bitwig_launcher` `{}`: see what is there. Leave a new project's default tracks alone; offer to delete them at the end.
3. Tempo and time signature: `bitwig_transport`

   ```json
   {"tempo": 120, "timeSignature": "4/4"}
   ```

4. Each track: `bitwig_create_track`; keep `created.id` from the reply.

   ```json
   {"kind": "instrument", "name": "Bass"}
   ```

5. Scenes, in the order of `song.json`. Name one that exists (`sceneName` is its exact current name from `bitwig_launcher`), or add one at the end. Both with `bitwig_edit_scene`:

   ```json
   {"sceneIndex": 0, "sceneName": "Scene 1", "name": "Verse"}
   ```
   ```json
   {"create": true, "name": "Chorus"}
   ```

   If the launcher already holds clips, add your scenes after them and count slots from there.
6. Each clip: `bitwig_write_clip`. Take the clip from `song.json`, remove `id` and `track`, add `trackId` and `slotIndex`.

   ```json
   {"trackId": "TRACK_ID", "slotIndex": 0, "name": "Bass A", "lengthBeats": 4, "stepsPerBeat": 4,
    "notes": [{"beat": 0, "pitch": 36, "velocity": 100, "duration": 0.5, "channel": 0}]}
   ```

   - Every note must start on the grid and end by `lengthBeats`. Use `stepsPerBeat` 4 for sixteenths, 12 for sixteenths and triplets, 96 or more for shifted timing.
   - More than 750 notes: write the first 750, add the rest with `bitwig_edit_clip` `setNotes`.
   - A filled slot is refused without `"replace": true`, which deletes the old clip first. Use it to repair a clip of your own that failed half-way.
   - On a busy computer a write can stop with "Bitwig shows no note at pitch ... to set gain on" although the notes arrived (measured: 2 of 14 writes under heavy load). Repeat the same call with `"replace": true`.
   - The reply compares the whole clip: `notesVerified` must equal your note count. No extra `bitwig_read_clip` is needed.
7. Sounds and levels: next two sections.
8. Markers, if wanted: `bitwig_cue_markers`. A marker already at that position is renamed, so list them first with `{"action": "list"}` in an existing song.

   ```json
   {"action": "upsert", "markers": [{"name": "Verse", "positionBeats": 0}, {"name": "Chorus", "positionBeats": 32}]}
   ```

## Add a sound

An instrument track without an instrument is silent. If you did not just create the track, look with `bitwig_devices` `{"trackId": "TRACK_ID"}` first, so that you do not add a second instrument. `bitwig_insert_device` adds one at the end of the chain:

```json
{"trackId": "TRACK_ID", "name": "Polymer", "location": "Devices"}
```

- `location` keeps a device apart from presets of the same name. If it is refused, the error lists the locations on offer.
- For a preset, search first with `bitwig_browser_search`, then insert the exact name with the same `location`. A device's name as location lists its presets.

  ```json
  {"trackId": "TRACK_ID", "location": "Polymer", "query": "bass"}
  ```

- Drums: an empty Drum Machine makes no sound, and the tools cannot fill its pads. Insert one of its presets (search with `"location": "Drum Machine"`), or use one track per drum with a single drum instrument such as `v9 Kick`. The tools cannot show which pitch plays which drum. 36 kick, 38 snare, 42 closed hat is the General MIDI habit; whether a preset follows it is for the user to hear.
- What the browser offers depends on the installed sound packages and the track type. Search instead of assuming a name.
- An effect goes after the instrument: insert it with the same call. To place it before a device, add `beforeDeviceIndex` and `beforeDeviceName` from `bitwig_devices`.
- To shape a sound, read `bitwig_device_parameters` (device index and name from `bitwig_devices`), then set remote controls by the page and control index it shows, with values from 0 to 1, through `bitwig_set_device_parameters`. The reply shows the real value in `display`; for an exact one such as 500 Hz, halve the interval until it matches. Several parameters fit in one call:

  ```json
  {"trackId": "TRACK_ID", "deviceIndex": 0, "deviceName": "Polymer",
   "parameters": [{"pageIndex": 0, "controlIndex": 0, "value": 0.6}]}
  ```

## Levels

`bitwig_set_track`; only the fields you pass change, and each is read back:

```json
{"trackId": "TRACK_ID", "volumeDb": -6, "pan": -0.2, "mute": false, "color": "#3366CC"}
```

Volume runs from -120 to 6 dB; `volumeDb: null` in a reply means silence. Pan runs from -1 to 1: 20 % right is 0.2. Sends go through `bitwig_set_track` too, with the index and exact name shown in the track list:

```json
{"trackId": "TRACK_ID", "sends": [{"sendIndex": 0, "sendName": "Reverb", "levelDb": -12}]}
```

## Check that it makes sound

Playing is audible, so tell the user first.

1. `bitwig_track_meters` `{"action": "reset"}`
2. `bitwig_launch` `{"sceneIndex": 0, "sceneName": "Verse"}`; wait a few bars.
3. `bitwig_track_meters` `{}`: `maximum` 0 on a track with notes means no sound: no instrument, a mute, or notes outside its range.
4. `bitwig_transport` `{"playback": "stop"}`, then `bitwig_launch` `{"action": "returnToArrangement"}`. Without the second call the launcher keeps control of the tracks and the Arranger stays silent.

This shows that there is a signal, not that it sounds right.

## Edit a clip

1. Find it with `bitwig_launcher`; note `trackId` and scene index.
2. Read all notes with `bitwig_read_clip` and keep them; this is your way back. Replies hold up to 300 notes; continue with `offset` until you have `noteCount`.

   ```json
   {"trackId": "TRACK_ID", "slotIndex": 2, "stepsPerBeat": 480}
   ```

   If you wrote the clip yourself, use its own `stepsPerBeat`: fine grids are slow (measured: 16 beats at 960 took 12 seconds to read and 24 to edit). Otherwise use the finest grid that fits, for reading and editing: 960 for clips up to 17 beats, 480 up to 34, 96 up to 170, 24 beyond. On a coarse grid a shifted note is shown on the step before it and loses its timing if you write it again.
3. Change only what was asked, with `bitwig_edit_clip` on the same grid:

   ```json
   {"trackId": "TRACK_ID", "slotIndex": 2, "stepsPerBeat": 480,
    "setNotes": [{"beat": 2, "pitch": 38, "velocity": 80}, {"beat": 3.5, "pitch": 41, "velocity": 90, "duration": 0.5}],
    "removeNotes": [{"beat": 3, "pitch": 40}]}
   ```

   - `setNotes` finds a note by `beat`, `pitch` and `channel`. If it exists, only the given fields change; if not, it is added and needs a `duration`. Copy `beat` from the read.
   - To move or transpose a note, remove the old one and set the new one in the same call. Leave out `gainDb` when it was read as `null`. If a new note lands where another is being removed, the call is refused: remove in one call, set in the next.
   - To change the length, pass `"loop": {"lengthBeats": 32}`. New notes beyond the old end fit in the same call.
4. The call fails if any other note changed. On success, compare the counts in the reply with your plan.

Do not rewrite an existing clip with `replace: true` to change a few notes: settings the tools cannot see, such as note chance or repeats, would be lost.

## Record launcher clips into the Arranger

This plays the clips at 666 BPM while Bitwig records, then restores tempo, loop, overdub, record arms and playhead. It is audible; tell the user first. The tools cannot read, move or delete Arranger clips, so only the user can see the result.

Limits: scenes 0 to 7; whole-beat lengths up to 512 per region; 1024 beats and 64 regions per call; one slot per track in each call.

1. The target range and the bar after it must be empty on every track you record, or the user agrees to record over them: recording runs past the end (measured: 1.6 to 2.5 beats). You cannot see what is there. A track you just created is empty, and so is a project the user calls empty; otherwise ask.
2. `bitwig_status`: `audioEngineActive` must be true. If not, ask the user to switch the audio engine on.
3. `bitwig_transport` `{}`: note `defaultLaunchQuantization` and set it to one bar with `{"defaultLaunchQuantization": "1"}`. Clips stop by this setting, so another value can cut them short or let them run on.
4. `bitwig_launch` `{"action": "returnToArrangement"}`, so that no other launcher clip plays into the recording.
5. Record one section per `bitwig_arrange_launcher_clips` call, from the start of the song to its end. Start and end every region on a bar line. Verse in slot 0, 8 bars of 4/4 from the start:

   ```json
   {"regions": [
     {"trackId": "TRACK_ID", "slotIndex": 0, "startBeats": 0, "lengthBeats": 32, "clipName": "Bass A"},
     {"trackId": "TRACK_ID_2", "slotIndex": 0, "startBeats": 0, "lengthBeats": 32, "clipName": "Keys A"}
   ]}
   ```

   The chorus is the next call, with `"slotIndex": 1, "startBeats": 32`. Keep this order, because each recording runs into the start of the section after it, and the next one cuts that off cleanly (measured). If you repeat a section, record the one that directly follows it again too. A call that spans other sections may record silence over them. Neighbouring regions of a track are merged, so a clip that should start again off its loop needs its own call.
6. Set `defaultLaunchQuantization` back to the value you noted.
7. Check. `recorded: true` only says that the recording ran. Ask the user to export with File > Export DAWproject. For a new song run `compare` with `song.json`; after an edit run `inspect` and check the recorded range. Without an export, report the arrangement as recorded but unchecked. After the last section a tail with extra notes remains; `compare` reports it as a recording overrun. Tell the user to shorten the last clips to the end of the song.

If a recording fails or is wrong, ask the user to delete the recorded clips in the Arranger before you repeat it.

To change a clip that exists only in the Arranger, the user can copy it into a launcher slot by hand; edit it there and let them put it back.

## Undo, delete, save

- `bitwig_invoke_action` `{"command": "undo"}` undoes one step of Bitwig's history. One changed note was one step (measured); other calls may make more, and the API cannot group them. The history also holds the user's own work.
- So repair with a precise edit from the notes you saved. Use undo only right after your own change: one step, then read the clip or track. Stop when it matches the saved state, or after three steps, and tell the user. The reply does not show changes to notes or levels.
- `bitwig_delete` takes one exact target, after the user agreed:

  ```json
  {"what": "clip", "trackId": "TRACK_ID", "slotIndex": 2, "clipName": "Bass A"}
  ```

  Others: `"track"` with `trackId`; `"device"` with `trackId`, `deviceIndex`, `deviceName`; `"scene"` with `sceneIndex`, `sceneName` (takes its clips along).
- Save, only when asked: `bitwig_invoke_action` `{"actionId": "Save"}`. Ask first whether the project was saved before; if not, Bitwig opens a dialog that only the user can answer (reported). Done when `observedChanges` shows `projectModified` going to false.
- Use no other action ids without checking them in `bitwig_actions` and knowing that they open no dialog.

## Time limits

Status, tracks, devices list, creating, setting and deleting tracks give up after 5 seconds; clip calls and recordings after 120. After a time-out the change may still have happened: read before you do anything else.
