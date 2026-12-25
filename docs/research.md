# Research summary

State on 2026-12-25. Nothing here was run against a live Bitwig Studio. **Verified** means read in a primary source (for an API method, the signature exists; behaviour is untested). **Reported** means claimed by a project or secondary source. **Unknown** needs a live test (U1 to U21); the list below says which ones v0.1 needs. Decisions are in [plan.md](plan.md).

## Summary

- The public controller API covers transport, tracks, Launcher clips, notes, devices and parameters. We found no way to address arbitrary Arranger clips, edit automation points or render audio.
- Edit existing songs live. We never write `.bwproject`.
- Generate new songs as DAWproject. `.mid` output is deferred: the chosen live bridge has no tool to insert it.
- The most capable existing bridge we found, bitwig-agent, uses private Bitwig internals. Supporting it as a user-installed option is an open decision.
- Gaps to fill: a Hermes integration (we found none), DAWproject generation (no surveyed project offers it as a tool), and a song-level workflow with read-back. The setup gap is small: the chosen bridge ships `setup` and `smoke` commands that know the Flatpak user folder ([setup][ab-setup]).
- Direction: a portable Agent Plugin that starts an existing agent-neutral MCP server, agent-bridge-for-bitwig; public API by default, no committed binaries.

## What the public API can and cannot do

From the API reference bundled with Bitwig Studio 6.1.10 (up to API 25). 6.2 Beta 1 adds API 26, and its projects do not open in older versions ([release notes][rn62]).

| Area | Public API 25 | Limits |
|---|---|---|
| Transport, tempo | Play, record, loop, position, tempo, time signature | No tempo-curve API found |
| Tracks | Create, rename, delete | Accessed through fixed-size bank windows |
| Launcher clips and scenes | Create, delete, duplicate, name scenes | |
| Notes | Set, clear, move, read; quantize, transpose | Windowed step grid; off-grid notes need a fine step |
| Note expressions | Velocity, pressure, timbre, pan, gain, chance, repeats and more | One value per note. Reported: written pressure did not persist in 6.1.7 ([limitations][ab-lim]) |
| Arranger clips | A cursor clip that follows the current selection | No method found to list, create, position or select arbitrary clips. Reported: Launcher clips can be recorded into the Arranger |
| Automation | Touch and set values, write modes, delete all | No reading or writing of points or curves |
| Devices | Insert Bitwig, VST2, VST3, CLAP devices; insert files; set parameters | Insertion fails silently |
| Markers | Add, read, launch | Added only at the playhead |
| Undo | Undo, redo | No grouping API found |
| Save, open | No typed method; application actions can be invoked | Reported: dialogs cannot be answered, no open or new ([limitations][ab-lim]) |
| Export, render | None found (the master recorder records live output) | UI actions open dialogs |

API 26 adds note offsets, root key and scale, and automation lanes without point editing ([Maven][maven]). Writes are asynchronous and values must be subscribed at extension start, so a bridge needs explicit targets and read-back.

## Project files

**`.bwproject`** is a proprietary binary format. We found no official specification and no maintained parser or writer. Inspecting a sample saved by 6.1.4 showed a `BtWg` header, a metadata block and an undocumented object tree, not a ZIP or XML container. Writing it risks corruption, so we do not.

**DAWproject** ([spec][dawproject], MIT, format 1.0) is a ZIP of XML plus media and plugin states. It covers tracks, sends, Arranger and Launcher clips, scenes, notes and expressions, automation, audio and plugin state, but describes only four built-in devices in detail (EQ, compressor, gate, limiter) and others at most by name and id. Bitwig opens it with File > Open or drag and drop and exports it from the File menu ([FAQ][faq]). Open issues list missing features such as muted notes, curved automation and clip gain ([issues][dp-issues]). What happens to native devices, Grid patches and modulators is unknown, so treat a round trip as lossy.

**MIDI** carries notes only, no devices or sound. Bitwig browses `.mid` files as note clips, and its MIDI export covers Arranger notes ([user guide][guide]).

| Task | Use |
|---|---|
| Change an existing song | Live controller API |
| Start a new song from scratch | A new DAWproject file, opened by the user; never overwrite |
| Add bulk note material | Note writes through the bridge, up to 750 notes per request ([limitations][ab-lim]). `.mid` is deferred |
| Exchange with other DAWs, extra backup | DAWproject export (lossy, never the only backup) |
| Reuse the user's sounds and patterns | Existing presets, clips and templates |

## Existing projects

Checked 2026-12-25 from repository metadata, READMEs and some source. Feature cells are mostly the projects' own claims.

| Project | Licence | Approach | Arranger support |
|---|---|---|---|
| [BANANASJIM/bitwig-agent][ba] | MIT | Java extension, MCP and CLI; public API plus version-matched private internals | Yes: clips, automation, markers (parts limited) |
| [zkyron-de/agent-bridge-for-bitwig][ab] | MIT | JavaScript controller script, MCP; public API | Records Launcher clips into it; markers |
| [ptaczek/daw-mcp](https://github.com/ptaczek/daw-mcp) | MIT | Java extension, MCP; also Ableton | No, Launcher only |
| [WeModulate/bitwig-mcp-server](https://github.com/WeModulate/bitwig-mcp-server) | MIT | Python MCP over DrivenByMoss OSC; last push 2025-04 | No (reported) |
| [fabb/WigAI](https://github.com/fabb/WigAI) | MIT | MCP server inside a Java extension; archived | No (reported) |
| [Axyom/openwig](https://github.com/Axyom/openwig) | GPL-3.0 | Mod of the application, MCP; internals; Windows x64 only | Yes (claimed) |

bitwig-agent is active, has tests, is labelled experimental and is mostly one author's work. It maps private classes per Bitwig build and refuses unknown builds for those features ([architecture][ba-arch]). It lists Linux 6.1.10 as a maintained host, and we found no switch to run it with public features only. Its local socket has no authentication ([SECURITY.md][ba-sec]).

Bitwig's EULA (Revision VII, `EULA.txt` in the installation), section 5.3, prohibits interference including decompilation, disassembly and reverse engineering; section 5.5 exempts uses that local law permits. We draw no legal conclusion. This repository ships and maintains nothing derived from Bitwig's private internals.

## Hermes v1.1 facts that affect us

From the [v1.1.0 release][hermes-rel] and source at that tag.

- A portable package is `plugin.json`, `mcp.json` and `skills/*/SKILL.md` ([plugin docs][h-plugins]). It gets no Hermes hooks, slash commands or settings wiring. A `plugin.yaml` in the same directory takes precedence over `plugin.json`.
- MCP tools are deferred by default: schemas load on demand ([tool search][h-tools]).
- Portable skill names match their directory (64 characters at most). The skill index shows 60 description characters by default.
- An MCP server can be gated on an installed Flatpak app ([application declarations][h-apps]).
- Third-party plugins are disabled until enabled. A `dangerous` install-scan result cannot be forced.
- The official catalog pins a commit SHA, is human reviewed and requires disclosure of network use, background processes and outside writes. It rejects committed binaries, so a compiled extension would need an attested CI build or a disclosed, checksummed download. A JavaScript controller script avoids this ([catalog rules][h-catalog]).

## Unknowns that need a live test

[M0](plan.md#m0-live-spike) answers these, at least for the chosen bridge and file writer:

| Unknown | M0 question |
|---|---|
| U1 (script loading only), U2 | 1 |
| U3, for the bridge's UDP port instead of `createRemoteConnection` | 6 |
| U8, U9 (off-grid notes and read-back; not the finest step) | 2 |
| U12 | 4 |

U18 is partly covered by M1's acceptance check (Bitwig closed). U14 is partly covered by M0 question 5 and M2's `compare` check, for the notes and clips we write.

The rest are not needed for v0.1: U4 to U7, U10, U11, U13, U15 to U17 and U19 to U21. The features are out of scope or have another route: the user opens and exports files by hand, and instruments are added live. U15 and U16 matter only if the owner decides to support bitwig-agent; U21 only for a catalog submission.

Flatpak and transport:

- U1. Do extensions and scripts load from `~/Bitwig Studio` under Flatpak, hot-reload, and release their ports?
- U2. Can a host process reach a server inside the sandbox? (The manifest shares the network.)
- U3. Does `createRemoteConnection` bind to loopback only?

Editing:

- U4. With public API only, can a chosen Arranger clip be selected, edited or created with notes?
- U5. Which file types does `insertFile` accept per insertion point (`.mid`, `.bwclip`, `.bwpreset`, audio, `.dawproject`), can the result reach the Arranger, and how is success confirmed?
- U6. How does MIDI insertion treat multiple tracks, tempo, CC and clip length?
- U7. Which action IDs cover open, import, export, save and record-to-Arranger, and which open dialogs?
- U8. What is the undo granularity of a batch of note writes?
- U9. What is the finest reliable step size, and are note reads complete after scrolling?
- U10. Does automation write capture script-driven value changes accurately?

Files:

- U11. Does `flatpak run` with a file path open a project or DAWproject, both cold and while running?
- U12. Does a minimal generated DAWproject import cleanly in 6.1.10?
- U13. Can it load a native Bitwig instrument, by device ID or embedded preset?
- U14. What survives an export and re-import round trip?

bitwig-agent, if supported:

- U15. Does it load and work under Flatpak, including its Grid documentation paths?
- U16. Do render and PipeWire capture work across the sandbox?

Hermes:

- U17. Does the Flatpak application declaration resolve?
- U18. How does the MCP server behave when Bitwig is closed or restarts?
- U19. Do portable MCP tools appear in a running session, or only after a reload?
- U20. How well does the model handle 25 tools compared with 136 (bitwig-agent's compact and full sets)?
- U21. Does catalog validation accept the chosen bridge artifact?

## Sources

- Bitwig: Control Surface API reference and `EULA.txt` shipped with 6.1.10; [6.1.10 release notes](https://bitwig.com/dl/Bitwig%20Studio/6.1.10/release_notes); [6.2 Beta 1 release notes][rn62]; [extension API on Maven][maven]; [user guide][guide]; [DAWproject FAQ][faq] and [repository][dawproject].
- Projects: the repositories linked in the table (pinned links are the revisions read), and [awesome-bitwig-mcp](https://github.com/Vanuan/awesome-bitwig-mcp/tree/6200dc6c72b3ca78a49b5ccceacc25e3732369b6), a community list with reviews.
- Hermes: [v1.1.0 release][hermes-rel] and the documentation linked above, at that tag.

[rn62]: https://downloads.bitwig.com/6.2%20Beta%201/Release-Notes-6.2-Beta-1.html
[maven]: https://maven.bitwig.com/com/bitwig/extension-api/maven-metadata.xml
[guide]: https://downloads.bitwig.com/documentation/Bitwig%20Studio%20User%20Guide%20English.pdf
[faq]: https://www.bitwig.com/support/technical_support/dawproject-file-format-faqs-62/
[dawproject]: https://github.com/bitwig/dawproject
[dp-issues]: https://github.com/bitwig/dawproject/issues
[ba]: https://github.com/BANANASJIM/bitwig-agent/tree/80573d1979e7a4ebae70ea7042abdda682b2d758
[ba-arch]: https://github.com/BANANASJIM/bitwig-agent/blob/80573d1979e7a4ebae70ea7042abdda682b2d758/docs/architecture.md
[ba-sec]: https://github.com/BANANASJIM/bitwig-agent/blob/80573d1979e7a4ebae70ea7042abdda682b2d758/SECURITY.md
[ab]: https://github.com/zkyron-de/agent-bridge-for-bitwig/tree/80c80e6a92dea9fe25ddf434014f19839763984c
[ab-setup]: https://github.com/zkyron-de/agent-bridge-for-bitwig/blob/80c80e6a92dea9fe25ddf434014f19839763984c/docs/setup.md
[ab-lim]: https://github.com/zkyron-de/agent-bridge-for-bitwig/blob/80c80e6a92dea9fe25ddf434014f19839763984c/docs/limitations.md
[hermes-rel]: https://github.com/NousResearch/hermes-agent/releases/tag/v1.1.0
[h-plugins]: https://github.com/NousResearch/hermes-agent/blob/v1.1.0/apps/docs/content/en/developer-guide/plugins/index.md
[h-tools]: https://github.com/NousResearch/hermes-agent/blob/v1.1.0/apps/docs/content/en/user-guide/features/tool-search.md
[h-apps]: https://github.com/NousResearch/hermes-agent/blob/v1.1.0/apps/docs/content/en/developer-guide/plugins/application-declarations.md
[h-catalog]: https://github.com/NousResearch/hermes-agent/blob/v1.1.0/plugin-catalog/README.md
