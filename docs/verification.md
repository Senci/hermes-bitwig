# Verification

What was run, and the result.

## Offline audio, 0.2.0

See [audio audit qualification](audio-audit.md#checks). Tests use generated signals, not a live session. An unchanged edit must not be flagged when one beat in a 32-beat baseline repeat drops by 12 dB. The same fixture checks that a separate 3 dB change is still located correctly.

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

### Sidechain ducking

The FX Grid patch from [sidechain-ducking.md](../plugin/skills/bitwig/references/sidechain-ducking.md#b-fx-grid-patch), same Bitwig and bridge, 2026-12-26.

| Check | Result |
|---|---|
| Measured: kick panned hard left and a synth group hard right in one recording, patch off, off again, on; Gain 0 dB, Rise 0.1 ms, Fall 20 ms, set with `bitwig_set_device_parameters` | -7.6, -16.2, -12.6, -4.8 dB in the first four 25 ms steps from the kick's start; back to normal at 100 ms. Mix was left at its default of 100 % and not read back. Approximate: this was a real-time recording, and later ones on the same machine had dropouts |
| Calculated from a recorded kick (75 ms, peak 0.89), not heard: Gain 0 and +6 dB, Fall 8, 12 and 20 ms | See the table on that page |

The Audio Sidechain and Note Sidechain modulators were not measured.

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
