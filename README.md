# hermes-bitwig

A plugin for [Hermes Agent](https://github.com/NousResearch/hermes-agent) that lets the agent write and edit songs in Bitwig Studio.

**Status: early release (0.2.0).** Live control and generated files work in our tests with Bitwig Studio 6.1.10 on Linux ([results](docs/verification.md)). Work on throwaway projects or saved copies.

## What it does

- **Live:** creates tracks, adds instruments, writes and edits Launcher clips and scenes, and sets levels in the open project, reading each change back. It can record Launcher clips into the Arranger.
- **By file:** turns a song description into a new [DAWproject](https://github.com/bitwig/dawproject) file with tempo, markers and arrangement, which you open in Bitwig yourself. It can also summarise a DAWproject file you exported.

Live control comes from [agent-bridge-for-bitwig](https://github.com/zkyron-de/agent-bridge-for-bitwig/tree/v2.2.0), a separate MCP server that talks to its own controller script inside Bitwig. This plugin starts it and adds workflow skills and Python scripts for files and analysis.

## Offline audio audit

[Compare exported audio](plugin/skills/audio-audit/SKILL.md) without opening Bitwig. From this checkout set `S="$PWD/plugin/skills/audio-audit"` and follow the private environment setup there. For an installed build use the `skill_dir` from `skill_view(name="bitwig:audio-audit")`. [Example manifest and metrics](plugin/skills/audio-audit/references/measure.md) · [design and checks](docs/audio-audit.md).

- “Audit this 145 BPM drop against three references. Which three timestamps matter?”
- “Here are aligned kick, bass and pre-duck prints. Why is the first bass weak?”
- “Compare B with A and A2. Check punch and the holdout before recommending it.”
- “Another session is recording. Use these exports only.”

Analysis needs no Bun, controller or live setup. Installing the full plugin still includes MCP; don't enable it during a recording. The analyzer reads local audio, never plays or uploads it, and prints JSON with file hashes. Keep manifests, audio and reports outside the repository. Anything passed to Hermes may reach your model provider.

## Requirements for live control and DAWproject

- Hermes Agent 1.1 or newer
- Bitwig Studio 6.1; the target is the Flatpak on Linux
- [Bun](https://bun.com), with `bunx` on the `PATH` Hermes uses; tested with 1.5.0. Node.js is not needed. Without Bun, see the [setup guide](plugin/skills/bitwig/references/setup.md#2-install-ask-first)
- Python 3.11 or newer for the DAWproject script

## Install

1. Start Bitwig once so that it creates its user folder. Then install the bridge's controller script and secret:

   ```sh
   bunx --bun agent-bridge-for-bitwig@2.2.0 setup
   ```

2. In Bitwig, open Settings > Controllers > Add Controller and choose Agent Bridge for Bitwig.

3. Install and enable the plugin:

   ```sh
   hermes plugins install Senci/hermes-bitwig/plugin --no-enable
   hermes plugins enable bitwig
   ```

4. Start a new Hermes session with a Bitwig project open and ask: "Which Bitwig project is open?"

Do step 1 first: without the secret the bridge does not start. The [setup guide](plugin/skills/bitwig/references/setup.md) has the details, checks and troubleshooting.

To update from an earlier version, run `hermes plugins update bitwig` between sessions and start a fresh session. Audio dependencies are separate; follow the [audio setup](plugin/skills/audio-audit/SKILL.md) before the first comparison.

To remove the plugin, run `hermes plugins remove bitwig`. The controller script, secret and log stay until you [uninstall the bridge](https://github.com/zkyron-de/agent-bridge-for-bitwig/blob/v2.2.0/docs/setup.md#uninstall).

## Examples

- "Create a bass track with Polymer and write a four-bar line in A minor at 124 BPM."
- "In the clip Bass A, move the last note up an octave. Change nothing else."
- "Record the Verse and Chorus scenes into the Arranger, 16 bars each."
- "Write a two-minute ambient piece as a DAWproject file with markers for each section."
- "Summarise the arrangement in this exported DAWproject file."

## Limits

- Existing Arranger clips cannot be edited directly. Recording into the Arranger covers the first eight scenes and at most 1024 beats at a time, and leaves a tail of about 1.5 to 2.5 beats after the last section that you trim by hand.
- No editing of automation curves or audio clips, and no audio export.
- You open, create, close and export projects yourself.
- Generated files contain no instruments. The agent can add them live after you open the file.
- A DAWproject export is only read, never imported back as an edit, because the format does not keep everything in a Bitwig project.

More: [limits](plugin/skills/bitwig/references/limits.md), [song format](plugin/skills/bitwig/references/song-format.md).

## Safety

- The plugin never generates or edits `.bwproject` files itself, and its script never overwrites a file. The bridge can trigger Bitwig's own Save, which updates the open project file; the agent is told to do that only when you ask.
- The agent is told to name the open project first, and to change an existing song only with your consent and a saved copy. This is guidance to the agent, not a technical lock.
- It does not depend on Bitwig's private internals.

## Network and local data

We confirmed the open port on Bitwig 6.1.10; the other points come from the bridge's documentation and source.

- Bitwig opens the bridge's UDP port 50701 on all network interfaces, and the controller API offers no way to limit it. Requests without a per-install secret are dropped. Block incoming UDP 50701 in your firewall if you do not trust your network ([bridge security policy](https://github.com/zkyron-de/agent-bridge-for-bitwig/blob/v2.2.0/SECURITY.md)).
- Any program running as your user can read the secret and control the bridge.
- The bridge logs requests and replies, including notes, to a file in your user configuration folder, and never deletes old entries.
- `bunx` downloads the bridge from npm into Bun's cache. Its version is pinned, but its own dependencies use version ranges, and the package has no provenance attestation.

What the agent reads from your project also goes to the model provider you use with Hermes.

## Tested versions

| Component | Version |
|---|---|
| Bitwig Studio | 6.1.10, Flatpak, Arch Linux |
| agent-bridge-for-bitwig | 2.2.0 |
| Bun | 1.5.0 |
| Hermes Agent | 1.1.1 |

What was run and what is still untested: [verification](docs/verification.md). The bridge's author reports testing 2.2.0 with Bitwig Studio 6.1.7 on Linux, macOS and Windows.

## Development

The tests need Python 3.11 or newer and `xmllint` (Debian and Ubuntu: `libxml2-utils`). They do not need Bitwig.

```sh
python -m pip install -r requirements-dev.txt
python -m pip install --only-binary :all: --require-hashes -r plugin/skills/audio-audit/scripts/requirements.lock
python -m pytest
hermes plugins validate plugin
hermes plugins doctor plugin --ci
```

Contributors and agents start with [AGENTS.md](AGENTS.md). Background: [goal](docs/goal.md), [plan](docs/plan.md), [research](docs/research.md).

## Credits

- [agent-bridge-for-bitwig](https://github.com/zkyron-de/agent-bridge-for-bitwig) by _zkyron (MIT), based on [Bitwig Control Deck](https://github.com/remymazmanian/bitwig-control-deck) by Remy Mazmanian (MIT)
- [DAWproject](https://github.com/bitwig/dawproject), the open format published by Bitwig (MIT)
- The [Blender plugin](https://github.com/NousResearch/hermes-official-plugins/tree/80025332933bf84fb3c7b68f369d9fe59a771e98/blender) for Hermes, our packaging model

Not affiliated with or endorsed by Bitwig GmbH. Bitwig Studio is a product of Bitwig GmbH.

## License

[MIT](LICENSE)
