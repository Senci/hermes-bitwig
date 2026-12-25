# hermes-bitwig

A plugin for [Hermes Agent](https://github.com/NousResearch/hermes-agent) that lets the agent write and edit songs in Bitwig Studio.

**Status: pre-release. Nothing here has been tested against a running Bitwig Studio yet.** Use throwaway projects only.

## What it does

- **Live:** creates tracks, adds instruments, writes and edits Launcher clips and scenes, and sets levels in the open project, reading each change back. It can record Launcher clips into the Arranger.
- **By file:** turns a song description into a new [DAWproject](https://github.com/bitwig/dawproject) file with tempo, markers and arrangement, which you open in Bitwig yourself. It can also summarise a DAWproject file you exported.

Live control comes from [agent-bridge-for-bitwig](https://github.com/zkyron-de/agent-bridge-for-bitwig/tree/v2.2.0), a separate MCP server that talks to its own controller script inside Bitwig. This plugin starts it and adds a workflow skill and a small Python script for the files.

## Requirements

- Hermes Agent 1.1 or newer
- Bitwig Studio 6.1; the target is the Flatpak on Linux
- Node.js 20 or newer, with `npx` on the `PATH` Hermes uses
- Python 3.11 or newer for the DAWproject script

## Install

1. Start Bitwig once so that it creates its user folder. Then install the bridge's controller script and secret:

   ```sh
   npx -y agent-bridge-for-bitwig@2.2.0 setup
   ```

2. In Bitwig, open Settings > Controllers > Add Controller and choose Agent Bridge for Bitwig.

3. Install and enable the plugin:

   ```sh
   hermes plugins install Senci/hermes-bitwig/plugin --no-enable
   hermes plugins enable bitwig
   ```

4. Start a new Hermes session with a Bitwig project open and ask: "Which Bitwig project is open?"

Do step 1 first: without the secret the bridge does not start. The [setup guide](plugin/skills/bitwig/references/setup.md) has the details, checks and troubleshooting.

To remove the plugin, run `hermes plugins remove bitwig`. The controller script, secret and log stay until you [uninstall the bridge](https://github.com/zkyron-de/agent-bridge-for-bitwig/blob/v2.2.0/docs/setup.md#uninstall).

## Examples

- "Create a bass track with Polymer and write a four-bar line in A minor at 124 BPM."
- "In the clip Bass A, move the last note up an octave. Change nothing else."
- "Record the Verse and Chorus scenes into the Arranger, 16 bars each."
- "Write a two-minute ambient piece as a DAWproject file with markers for each section."
- "Summarise the arrangement in this exported DAWproject file."

## Limits

- Existing Arranger clips cannot be edited directly. Recording into the Arranger covers the first eight scenes and at most 1024 beats at a time.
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

These points come from the bridge's documentation and source; we have not checked them on a running Bitwig.

- Bitwig opens the bridge's UDP port 50701 on all network interfaces, and the controller API offers no way to limit it. Requests without a per-install secret are dropped. Block incoming UDP 50701 in your firewall if you do not trust your network ([bridge security policy](https://github.com/zkyron-de/agent-bridge-for-bitwig/blob/v2.2.0/SECURITY.md)).
- Any program running as your user can read the secret and control the bridge.
- The bridge logs requests and replies, including notes, to a file in your user configuration folder, and never deletes old entries.
- `npx` downloads the bridge from npm. Its version is pinned, but its own dependencies use version ranges, and the package has no provenance attestation.

What the agent reads from your project also goes to the model provider you use with Hermes.

## Tested versions

None yet. The bridge's author reports testing version 2.2.0 with Bitwig Studio 6.1.7, on Linux as a Flatpak.

## Development

The tests need Python 3.11 or newer and `xmllint` (Debian and Ubuntu: `libxml2-utils`). They do not need Bitwig.

```sh
python -m pip install -r requirements-dev.txt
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
