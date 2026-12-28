# Bitwig plugin for Hermes Agent

Lets Hermes write and edit songs in an open Bitwig Studio project, and generate new songs as DAWproject files. Early release (0.1.0), tested with Bitwig Studio 6.1.10 (Flatpak) on Linux.

Requirements, installation, examples and limits are in the [project README](https://github.com/Senci/hermes-bitwig#readme). The setup steps are in [setup.md](skills/bitwig/references/setup.md).

For offline comparisons see [audio-audit](skills/audio-audit/SKILL.md). Its optional Python wheels install into a separate environment. It reads local manifests and exports, optionally pipes decoded samples to FFmpeg, and prints private measurements and file hashes. It does not use the bridge. Enabling the full plugin can start the bridge independently.

## What it runs and stores

- Hermes starts `bunx --bun agent-bridge-for-bitwig@2.2.0`, a third-party MCP server. `bunx` downloads it from npm into Bun's cache. The version is pinned, but its dependencies use version ranges and the package has no provenance attestation.
- The bridge's `setup` command, which you approve or run yourself, writes a controller script to Bitwig's user folder and a secret to your user configuration folder.
- Bitwig opens UDP port 50701 on all network interfaces. Requests without the secret are dropped. Block the port in your firewall if you do not trust your network.
- Any program running as your user can read the secret and control the bridge.
- The bridge logs requests and replies, including notes, to a file in your user configuration folder.
- The skill's Python script reads and writes only the song files it is given, and never overwrites one.

Not affiliated with or endorsed by Bitwig GmbH. [MIT](LICENSE); the bridge is a separate MIT project by _zkyron.
