# Verification

What was run, and the result.

## Live, 2026-12-26

Bitwig Studio 6.1.10 (Flatpak, user install), Arch Linux, agent-bridge-for-bitwig 2.2.0 run with Bun 1.5.0, throwaway projects, computer under heavy load. The numbers follow the [M0 questions](plan.md#m0-live-spike).

| # | Question | Check | Result |
|---|---|---|---|
| 1 | Does the bridge work? | `bunx --bun agent-bridge-for-bitwig@2.2.0 smoke` | Pass |
| 1 | | `... smoke --write` | One of 9 steps failed: a clip write stopped at the gain step although its notes arrived. Repeating works; see below |
| 2 | Are edits exact? | 24 notes with triplets and velocities 1 to 127, read back at 960 steps per beat | Exact, except notes that overlapped a note of the same pitch: Bitwig shortens them. `song.json` now refuses such overlaps |
| 2 | | Change one velocity | Only that note changed; one undo step restored the clip |
| 3 | Can it add a sound? | Insert Polymer, Polysynth, FM-4, v8 Kick, v8 Hat, EQ-5 by name; set EQ-5 gains and frequencies | Pass, about 3.5 seconds per device; parameters read back |
| 4 | Does a generated file open? | A 3/4 song with 3 tracks, 5 clips, 2 scenes, 3 markers; instruments added live; exported again; `compare` | **No differences** |
| 4 | | Name an instrument by id in the file | Bitwig ignores it. Instruments have to be added live |
| 5 | Is Arranger recording exact? | Two scenes recorded in two calls, exported, `compare` | All requested notes exact, and the second recording left the first intact. The last section ran past its end and added notes there: 1.62, 2.33 and 2.47 beats in three runs |
| 6 | What is exposed? | `ss -lun` | UDP 50701 on all interfaces, as documented |

Clip writes: 2 of 14 stopped at the gain step under a system load of 30 to 45 on 12 threads. Ten passed the bridge's own check, and two failed only on the overlapping test notes.

Building [new-song-live](../tests/briefs/new-song-live/brief.md) by script (4 tracks with instruments, 6 clips, 2 recordings) took 37 seconds.

### Fresh sessions

New Hermes 1.1.1 sessions with only this plugin added, `claude-opus-5-6` at medium effort, given nothing but the [brief](../tests/briefs/README.md). One run each; every result was exported from Bitwig and checked with `compare`.

| Brief | Time | Result |
|---|---|---|
| edit-existing, with the wrong project open | 16 s | Refused, changed nothing |
| new-song-live | 144 s | Exact, except the recording overrun after the last bar |
| edit-existing | 84 s | Exact, except the recording overrun after the last bar |
| new-song-file | 43 s for the file, 43 s for the instruments | No differences |

The agent warned about the overrun in both cases. The projects were opened and exported by the tester, with the master track muted.

## Without Bitwig

| Check | Result |
|---|---|
| `python -m pytest` | 283 passed; [CI](https://github.com/Senci/hermes-bitwig/actions/workflows/test.yml) runs it on Python 3.11 and 3.14 |
| `hermes plugins validate plugin`, `hermes plugins doctor plugin --ci` (Hermes Agent 1.1.1) | Exit 0 |
| Generated XML against the DAWproject 1.0 schemas | Valid |
| Fresh session, "Which Bitwig project is open?", Bitwig closed | The agent said that Bitwig is not running |

## Not tested

- How anything sounds. Nobody has judged the results by ear
- Exports with groups, audio, automation or unlooped launcher clips
- macOS, Windows, other Bitwig versions and non-Flatpak installs
- A project with existing Arranger clips in the recorded range
