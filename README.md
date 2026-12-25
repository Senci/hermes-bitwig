# hermes-bitwig

**Status: planning. There is nothing to install yet, and nothing here has been tested against a running Bitwig Studio.**

A planned plugin for [Hermes Agent](https://github.com/NousResearch/hermes-agent) 1.1+ that lets the agent write and edit songs in Bitwig Studio. The first target is Bitwig Studio 6.1 as a Flatpak on Linux.

## What v0.1 is meant to do

- Create tracks, add instruments, write and edit clips and scenes, and set levels in the open project, reading each change back.
- Record launcher clips into the Arranger.
- Generate a new song as a [DAWproject](https://github.com/bitwig/dawproject) file, which you open in Bitwig yourself.
- Summarise a DAWproject file that you exported from Bitwig.

It will not edit Arranger clips directly, edit automation curves or audio clips, or render audio. The [plan](docs/plan.md#7-out-of-scope-for-v01) has the full list.

## How it will work

- **Live:** the plugin starts [agent-bridge-for-bitwig](https://github.com/zkyron-de/agent-bridge-for-bitwig/tree/v2.2.0), a separate MCP server. It talks to its own controller script inside Bitwig, which uses the public controller API.
- **Files:** a small Python script writes and reads DAWproject files.
- **Workflow:** a skill tells the agent how to go from a brief to a song and check the result.

## Boundaries

- The plugin never generates or edits `.bwproject` files itself, and its script never overwrites a file. The bridge can trigger Bitwig's own Save, which updates the open project file; the agent is told to do that only when you ask.
- It does not depend on Bitwig's private internals.
- The agent is told to name the open project first, and to change an existing song only with your consent and a saved copy. This is guidance to the agent, not a technical lock.

## Network and local data

These points come from the bridge's documentation and source; we have not checked them on a running Bitwig.

- Bitwig opens the bridge's UDP port 50701 on all network interfaces, and the controller API offers no way to limit it. Requests without a per-install secret are dropped. Block incoming UDP 50701 in your firewall if you do not trust your network ([bridge security policy](https://github.com/zkyron-de/agent-bridge-for-bitwig/blob/v2.2.0/SECURITY.md)).
- Any program running as your user can read the secret and control the bridge.
- The bridge logs requests and replies, including notes, to a file in your user configuration folder.
- `npx` downloads the bridge from npm. Its version will be pinned, but its own dependencies use version ranges, and the package has no provenance attestation.

## Documents

- [Goal](docs/goal.md): what v0.1 must achieve
- [Plan](docs/plan.md): architecture, decisions, milestones
- [Research](docs/research.md): findings, sources, open questions

## Credits

- [agent-bridge-for-bitwig](https://github.com/zkyron-de/agent-bridge-for-bitwig) by _zkyron (MIT), based on [Bitwig Control Deck](https://github.com/remymazmanian/bitwig-control-deck) by Remy Mazmanian (MIT)
- [DAWproject](https://github.com/bitwig/dawproject), the open format published by Bitwig (MIT)
- The [Blender plugin](https://github.com/NousResearch/hermes-official-plugins/tree/80025332933bf84fb3c7b68f369d9fe59a771e98/blender) for Hermes, our packaging model

Not affiliated with or endorsed by Bitwig GmbH. Bitwig Studio is a product of Bitwig GmbH.

## License

[MIT](LICENSE)
