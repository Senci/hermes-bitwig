# Limits

Sources:

- **[M]** measured by this project on Bitwig 6.1.10, Linux Flatpak: [verification](https://github.com/Senci/hermes-bitwig/blob/main/docs/verification.md)
- **[B]** reported by the bridge's author, measured on Bitwig 6.1.7: [limitations](https://github.com/zkyron-de/agent-bridge-for-bitwig/blob/v2.2.0/docs/limitations.md), [tools](https://github.com/zkyron-de/agent-bridge-for-bitwig/blob/v2.2.0/docs/tools.md)
- **[S]** read in the bridge's 2.2.0 source; the effect in Bitwig is untested
- **[A]** Bitwig's controller API reference, API 25, shipped with 6.1.10
- **[D]** [DAWproject 1.0](https://github.com/bitwig/dawproject/tree/v1.0.0)

Limits of the song file itself are in [song-format.md](song-format.md).

## Neither route can

- Edit clips that are already in the Arranger. No API method was found to list or address them [A]. The live route can only record launcher clips into it [B].
- Read automation curves or edit their points. The API offers neither [A]; DAWproject can store them [D], but this plugin's script does not. The bridge can only switch on automation write (`automationWrite` in `bitwig_transport`), so that Bitwig records parameter changes made during playback [S]; this skill has no workflow for it.
- Edit audio clips, or render and export audio.
- Open, create or close a project, or answer a dialog [B]. The user opens and exports files.
- Edit an existing song through a file. DAWproject describes only four built-in devices in detail (EQ, compressor, gate, limiter) and others at most by name and id [D], so exporting and importing again can lose devices or their settings.

## Live limits for songwriting

| Subject | Limit |
|---|---|
| Tracks | First 64 main and 16 effect tracks; clips and devices on main tracks only [B] |
| Clip | 512 beats, 4096 notes; 750 notes per write or edit, 300 per read [B] |
| Note grid | Starts must lie on `stepsPerBeat`. Clip length x `stepsPerBeat` at most 16384: 170 beats at 96 [B] |
| Devices | Top level only, 32 per track; nothing inside containers [B] |
| Samples | By absolute file path, on instrument or hybrid tracks [B] |
| Note pressure | Not offered; it did not persist [B] |

Recording into the Arranger (`bitwig_arrange_launcher_clips`):

- Launcher slots 0 to 7, whole-beat lengths of at most 512, 64 regions and 1024 beats per call [B].
- One slot per track and call. A track that plays clip A and then clip B needs two calls [S].
- Regions of a track that touch are merged into one; the clip does not restart at the seam [S].
- Start and end regions on bar lines. Later starts are launched with one-bar quantization, and stops follow the project's default launch quantization, so set that to `1` first [S].
- `clipName` is not checked against the slot. Read the launcher first [S].
- Success means the recording ran to its end. The Arranger content is not read back [S]; to check it, the user exports a DAWproject and you run `compare`.
- Recording replaces what is in its range and runs past the end: 1.6 to 2.5 beats in three runs, enough to add audible notes [M]. The next section recorded there cuts the tail off cleanly; after the last section it stays, and the user has to trim it. Record only where the range and the bar after it are empty.
- It runs the transport at 666 BPM and then restores tempo, loop, arming and playhead [B]. Tell the user before starting.

## Surprises

- `bitwig_status` returns the project's name, not its path [S]. Two projects can share a name: ask if in doubt.
- Address tracks by id. Default names ("Inst 1") change when tracks move or get their first instrument [B].
- Name every scene. Default scene names are renumbered, so the name check cannot catch a moved scene [B].
- Reading on a coarse grid moves off-grid notes to the step before. Read with `stepsPerBeat` 96 or finer when timing matters [B].
- A clip's length is its loop; change `loop.lengthBeats` [B].
- `gainDb: null` on a note normally means "never set" and plays at 0 dB; the API reports silence the same way [B].
- For silence use mute. The lowest level is -120 dB [B].
- The browser offers only what fits the insertion point, and its type and category names follow Bitwig's display language [B].
- Direct device parameters move in 1/127 steps; remote controls are finer [B].
- Tools briefly change the user's selection; `bitwig_create_track` leaves the new track selected [B].
- Moving the playhead also moves the play start marker [B].
- Two notes of the same pitch may not overlap: Bitwig shortens the first [M].
- A clip write can stop half-way on a busy computer although the notes arrived; repeat it with `replace: true` [M].
- Bitwig ignores instruments named in a DAWproject file [M]. Add them live.
- One tool call may be several undo steps: the API has no way to group them [A]. Check after each undo.
- Save overwrites the open project file. On a project that was never saved it opens a dialog only the user can answer [B]. Save only when asked.

## Data and network

- Bitwig listens on UDP 50701 on all network interfaces; the API takes a port but no address [A]. Requests without the secret are dropped, and replies go only to 127.0.0.1 [S]. See the firewall note in [setup.md](setup.md#firewall).
- Any program running as the same user can read the secret and control Bitwig.
- The bridge logs every request and reply, including project, track and clip names and notes, to `~/.config/agent-bridge-for-bitwig/logs/agent-bridge-for-bitwig.jsonl`. Long replies are cut, and nothing deletes old entries [S]. The user may delete the file.
- The bridge itself sends nothing over the network [B]. `bunx` contacts the npm registry to download the package and its dependencies. Its own version is pinned; its dependencies are version ranges [S].
- What the tools return becomes part of the conversation and goes to the user's model provider.
