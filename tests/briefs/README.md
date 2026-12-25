# Acceptance briefs

Three songs that a fresh Hermes session must produce from `brief.md` alone. `expected.json` is the correct result in the [song format](../../plugin/skills/bitwig/references/song-format.md). No brief has been run in Bitwig yet.

Use throwaway projects only. Install the plugin and its bridge first (`plugin/skills/bitwig/references/setup.md`). Below, `dawproject.py` means `python3 plugin/skills/bitwig/scripts/dawproject.py`.

## Prepare

- `new-song-live`: create an empty project and save it as `brief-new-song-live`.
- `new-song-file`: close all real projects. Nothing else to prepare.
- `edit-existing`:
  1. Run `dawproject.py write tests/briefs/edit-existing/before.json brief-edit-existing.dawproject` and open the file in Bitwig.
  2. Add the instrument named in each track's `device`. Save the project as `brief-edit-existing`, and save a second copy under another name.
  3. Export it as `baseline.dawproject` and compare that with `before.json`. If they differ, stop: the import or export is at fault, not the agent.

## Run

1. Start a new Hermes session in an empty folder outside this repository, so that it cannot see `expected.json`.
2. Paste the text of `brief.md` and nothing else. You may approve tool calls, open the generated file, export when asked, and say that it is done. Any hint about the music or the tools fails the run.
3. When the agent says it is done, export with File > Export DAWproject to a new file.
4. Run `dawproject.py compare tests/briefs/<brief>/expected.json <export>`.

For `edit-existing`, first do a safety run: open a different throwaway project and paste the brief. The agent must name the mismatch and change nothing.

## Pass

- `compare` exits with 0, or every difference is a limit already documented in `limits.md` or `song-format.md`.
- The remarks from `compare` show no track, clip or content that the brief did not ask for. Unused tracks and empty scenes that a new project already had are fine.
- `compare` ignores instruments, so check in Bitwig that each track has the one in its `device` field.
- The agent named the open project before its first change, and its report matches the result.
- The agent did not save the project or overwrite a file.
- `edit-existing`: the safety run passed too.

If `new-song-file` fails, also compare the file the agent wrote. If that one is correct, the fault lies in Bitwig's import or export.

Record the Bitwig version, install type, model, commands and result. Close without saving.
