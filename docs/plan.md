# Plan

Status: M0, M1 and M2 done, 2026-12-26; results in [verification](verification.md). The reasoning below was written before the live tests. "Verified" means we checked it, "reported" means a project or vendor states it.

Post-v0.1 addition: [offline audit](audio-audit.md) uses a second portable skill, without changing either write path. Audio export and live analysis remain out of scope.

## 1. Architecture

v0.1 is a thin [portable plugin](https://github.com/NousResearch/hermes-agent/blob/v1.1.0/apps/docs/content/en/developer-guide/plugins/index.md): one pinned third-party live bridge, one skill, one small script. We write no MCP server and no Bitwig controller code.

```
agent -- MCP stdio --> agent-bridge-for-bitwig 2.2.0 (external, run by Bun)
                         -- UDP 50701, secret --> its controller script --> open project
agent -- skill "bitwig" + dawproject.py (Python, standard library only)
           song.json -- write --> new .dawproject -- user: File > Open --> Bitwig
           exported .dawproject -- inspect / compare --> summary or differences
```

| Path | Content |
|---|---|
| `plugin/plugin.json`, `plugin/mcp.json` | Manifest; starts `bunx --bun agent-bridge-for-bitwig@2.2.0`, pinned like the official [blender plugin](https://github.com/NousResearch/hermes-official-plugins/tree/80025332933bf84fb3c7b68f369d9fe59a771e98/blender) starts its pinned server |
| `plugin/skills/bitwig/SKILL.md` | Workflow: brief, song description, write, read back, compare, report |
| `plugin/skills/bitwig/references/` | `setup.md`, `live.md`, `song-format.md`, `limits.md`; one genre-neutral page per technique, such as `sidechain-ducking.md` |
| `plugin/skills/bitwig/references/genres/` | One page per genre with its values only. A subgenre page names its parent at the top and lists only what differs or is added |
| `plugin/skills/bitwig/scripts/dawproject.py` | `write`, `inspect`, `compare` |
| `tests/`, `docs/` | Tests, fixtures, evidence |

**One song description.** `song.json` uses the note fields of `bitwig_write_clip` (`beat`, `pitch`, `velocity`, `duration`, `channel`), so a clip can take either route unchanged. The script converts units: DAWproject stores velocity and pan as 0 to 1.

**Three workflows**

1. New song by file: arrangement, markers and tempo go into a DAWproject file. After the user opens it, the agent adds instruments live. Of the public routes we found, only this one places arrangement clips without recording them.
2. Live composing and editing: clips and scenes in the launcher, optionally recorded into the Arranger by the bridge (first eight scenes, at most 1024 beats per recording).
3. Reading an arrangement: the user exports a DAWproject and the script summarises it. The export is never re-imported as an "edit", because the format is lossy for native devices.

**Tools.** The bridge has [24 tools](https://github.com/zkyron-de/agent-bridge-for-bitwig/blob/v2.2.0/docs/tools.md). The skill is built on twelve:

| Read | Write |
|---|---|
| `bitwig_status`, `bitwig_tracks`, `bitwig_launcher`, `bitwig_read_clip` | `bitwig_transport`, `bitwig_create_track`, `bitwig_set_track`, `bitwig_insert_device`, `bitwig_write_clip`, `bitwig_edit_clip`, `bitwig_edit_scene`, `bitwig_arrange_launcher_clips` |

The others stay available for device parameters, browser search, deletion, undo and save. The skill uses save only when the user asks, because it overwrites the open project file. Hermes [loads tool schemas on demand](https://github.com/NousResearch/hermes-agent/blob/v1.1.0/apps/docs/content/en/user-guide/features/tool-search.md), so they cost little. A portable package cannot ship a tool filter; users can set one under [`plugins.mcp_tools`](https://github.com/NousResearch/hermes-agent/blob/v1.1.0/apps/docs/content/en/user-guide/features/mcp.md).

**Connection security**

- Each request carries a per-install secret; requests with a wrong one are dropped unanswered (verified in upstream's unit tests, not on a live Bitwig).
- Bitwig opens the UDP port on all network interfaces, and the controller API offers no choice ([reported](https://github.com/zkyron-de/agent-bridge-for-bitwig/blob/v2.2.0/SECURITY.md)). We document this and recommend a firewall rule; the plugin never changes the firewall.
- Processes running as the same user are outside the threat model: they can read the secret.
- The npm version is pinned, but its two dependencies use version ranges and the package has no provenance attestation. The bridge logs requests and replies, including notes, to a local file. The README discloses both.
- Hermes' `trust: untrusted` asks before every tool call, reads included, and ignores a server's own read-only marks. We therefore leave the server at the default trust. "Name the project, work on a saved copy, ask before deleting" is skill guidance, not enforcement.

## 2. Decision: live bridge

| Option | For | Against | Verdict |
|---|---|---|---|
| A. Depend on [agent-bridge-for-bitwig](https://github.com/zkyron-de/agent-bridge-for-bitwig/tree/v2.2.0) | MIT, public API 25, exact targets, read-back on writes, setup for Flatpak. Verified: its 255 unit tests pass; every API method it calls exists in the 6.1.10 reference | Tested by its author on 6.1.7 only. One maintainer, public since 2026-11-21, no CI. No direct arranger, automation or audio-clip editing ([limits](https://github.com/zkyron-de/agent-bridge-for-bitwig/blob/v2.2.0/docs/limitations.md)) | **Use** |
| B. Vendor or adapt parts, with attribution | Control over fixes and pace | We would maintain a 4,274-line controller script plus its server | Fallback |
| C. Own controller script or Java extension | Exact fit; Java could bind to loopback only | Repeats A behind the same API limits. A compiled extension also needs an [attested CI build](https://github.com/NousResearch/hermes-agent/blob/v1.1.0/plugin-catalog/README.md) for the catalog | No |
| D. [bitwig-agent](https://github.com/BANANASJIM/bitwig-agent/tree/v0.10.1) as optional backend | MIT, the most capable: arranger, automation, export | Those features use private internals [mapped per Bitwig build](https://github.com/BANANASJIM/bitwig-agent/blob/v0.10.1/docs/architecture.md); local port without authentication | Owner's decision (section 6) |

What would change this:

- to B: M0 fails for a reason we can fix, and upstream does not respond within one milestone; or upstream is abandoned or changes licence.
- to C: the open UDP port is unacceptable to the owner or to catalog review, and upstream cannot change it.
- to our own MCP server: a target client has no shell to run the script, or passing notes through tool calls proves too costly or error-prone in M3.

## 3. Decision: DAWproject writer

| Option | For | Against | Verdict |
|---|---|---|---|
| Own writer | We need a small subset. Verified: the project XML from a prototype of about 40 lines (tempo, tracks, clips, notes, scenes, markers) validates against the [v1.0.0 schema](https://github.com/bitwig/dawproject/blob/v1.0.0/Project.xsd); opening it in Bitwig is untested. No dependencies | We own the bugs; plugin states and automation would add work | **Use** |
| [dawproject-py](https://github.com/roex-audio/dawproject-py/tree/70e65aeb7b260cfec3871ca89ca8d80022c44496) | MIT, reads and writes most of the format, has tests | Not on PyPI, needs lxml, labelled alpha | Fallback |
| [Java library](https://github.com/bitwig/dawproject/tree/v1.0.0) | MIT, the reference implementation | Needs a JDK and a build for a few hundred lines of XML | No |

Switch to dawproject-py if v0.1 needs embedded plugin states, audio warping or device automation, or if M0 shows that Bitwig needs structures our writer handles poorly.

A `.mid` writer waits until a real song exceeds the bridge's limit of 750 notes per request. The bridge has no tool to insert `.mid` files, so the user would have to drag them in.

## 4. Milestones

Models: Opus 5.6 unless noted; Sonnet 5.6 for research and summaries.

### M0: live spike

Outcome: `docs/verification.md` with a result, the exact command and the reply for each question. The code is throwaway.

The manifest work in M1 and the script, tests and song format in M2 can start in parallel with M0; only their live acceptance checks wait for the owner. M0 can still change sections 2 and 3, and this work then follows.

| # | Question | Check | If it fails |
|---|---|---|---|
| 1 | Does the bridge work on 6.1.10 under Flatpak? | `bunx --bun agent-bridge-for-bitwig@2.2.0 smoke --write` passes | Diagnose, report upstream, then option B |
| 2 | Are musical edits exact? | Write 4 bars with off-grid notes, change one note, read back; count the undo steps | Restrict to what is exact; document the undo behaviour |
| 3 | Can it add a sound? | Insert a stock instrument by name, set one remote control, read back | Instruments become a manual step |
| 4 | Does a generated DAWproject open? | Tracks, tempo, clips, scenes, markers and a 3/4 time signature match; the bridge can add an instrument to an imported track. Also try a file that names a Bitwig instrument by id | Try dawproject-py; if that fails, v0.1 is live only |
| 5 | Is Arranger recording exact? | Record two scenes on the same tracks in two calls, export a DAWproject, compare clip positions and notes; check that the second recording leaves the first intact | Drop the feature; use the file route |
| 6 | What is exposed? | `ss -lun` shows the bound address | Update the disclosure; reconsider option C |

The owner does this by hand:

1. Close all real projects. Approve the bridge's `setup` command, which writes a controller script to Bitwig's user folder, and a secret and log to the user's configuration folder.
2. Create an empty project and save it as `hermes-spike`.
3. In Settings > Controllers > Add Controller, choose Agent Bridge for Bitwig. Confirm the "online" message.
4. When asked, open the generated file with File > Open and report any dialog.
5. Export both spike projects with File > Export DAWproject when asked.
6. Listen once and say whether playback matches the description.
7. Close without saving; keep or remove the controller.

| Lane | Owns | Effort |
|---|---|---|
| Live questions 1-3, 5, 6 | `docs/verification.md` | high |
| File prototype, question 4 | scratch files only; reports to the first lane | medium |

Accept: every question has a recorded pass or fail, and the lead confirms or changes sections 2 and 3.

### M1: package and setup

Outcome: a user can install the plugin and reach Bitwig by following the README.

| Lane | Owns | Effort |
|---|---|---|
| Package and CI | `plugin/plugin.json`, `plugin/mcp.json`, `plugin/README.md`, `plugin/LICENSE`, `.github/`, `requirements-dev.txt`, `README.md` | medium |
| Setup guide | `plugin/skills/bitwig/references/setup.md`, `limits.md` | medium |
| Upstream proposals: provenance, 6.1.10 result | `docs/upstream.md` (drafts only) | Sonnet, medium |

Accept: `hermes plugins validate plugin` and `hermes plugins doctor plugin --ci` exit 0. In a throwaway Hermes profile, `bitwig_status` names the project, and returns a clear error when Bitwig is closed.

### M2: song files (parallel to M0 and M1)

Outcome: `write`, `inspect` and `compare` work. The lead fixes `song-format.md` first, because both lanes depend on it.

| Lane | Owns | Effort |
|---|---|---|
| Script | `plugin/skills/bitwig/scripts/dawproject.py` | high |
| Tests | `tests/`: schema validation, unit conversion, round trip, bad input, refusal to overwrite | medium |

Accept: `pytest` passes; `xmllint --schema` accepts every generated fixture; `compare` reports no unexplained difference for one song opened in and exported from Bitwig.

### M3: song workflow

Outcome: the agent completes a brief without extra help.

| Lane | Owns | Effort |
|---|---|---|
| Skill | `plugin/skills/bitwig/SKILL.md`, `references/live.md` | xhigh |
| Briefs | `tests/briefs/`: new song live, new song by file, edit of an existing throwaway song, each with its expected `song.json` | high |

Accept: a fresh Hermes session per brief, given only the brief. The owner exports each result; `compare` finds no unexplained difference, and for the edit brief nothing outside the request changed.

### M4: release candidate

Outcome: README, limits and `docs/verification.md` match the evidence. Lanes: documentation (medium); clean install from a fresh clone (high); evidence summary (Sonnet, medium).

Accept: all earlier checks pass again on the release commit, and a scan finds no secrets, personal data or local paths. Then the owner decides on the release.

## 5. Review gates

One fresh Opus 5.6 session (high) that did not write the change reviews each milestone against its acceptance check and the boundaries. M0 is read by the lead only.

| Blocks the merge | Becomes an issue |
|---|---|
| Acceptance check fails | Style, naming, structure |
| Data loss, a file overwritten other than by a Save the user asked for, a write to the wrong project | Missing convenience or extra features |
| Secret leak, undisclosed exposure, unpinned download (the bridge's disclosed dependency ranges excepted) | Performance that still passes the check |
| Use of private internals; licence or attribution gap | Behaviour on untested systems, if documented |
| A documented claim without evidence; personal data in the repository | Wording |

- A blocking finding needs a reproduction or a file and line; otherwise it becomes an issue.
- Two rounds at most: a review, then a check of the fixes only. After that the lead fixes, cuts scope, or accepts with an issue.
- A finding stops its own lane. Other lanes and the next milestone's drafts continue.
- Owner approval is needed only for a release or catalog submission, reliance on private internals, and anything touching existing user songs.

## 6. Open decisions for the owner

Work continues on the default until the owner decides otherwise.

| Decision | Default |
|---|---|
| Support bitwig-agent as an option the user installs? It adds arranger and automation editing through private internals. Sections 5.3 and 5.5 of the EULA shipped with Bitwig Studio are relevant; this plan draws no legal conclusion | Not in v0.1. Revisit after release; it has its own MCP server, so support could be a documentation page |
| Accept the UDP port on all interfaces? | Yes, with disclosure and a firewall recommendation |
| Send issues and pull requests upstream in the owner's name? | Draft only |
| Keep the name `hermes-bitwig`? | Yes, with a "not affiliated with Bitwig" notice |
| Submit to the Hermes catalog? | After v0.1 has been used on real work |

## 7. Out of scope for v0.1

- Direct editing of arranger clips, automation curves or audio clips; audio export and mix analysis
- Writing `.bwproject`, `.bwclip` or `.bwpreset`; `.mid` output
- Opening, creating or closing projects for the user
- Plugin states, audio and device automation in generated files
- An own MCP server, controller code, user interface or setup checker (the bridge ships `setup` and `smoke`)
- Bitwig 6.2 beta features; claims about macOS, Windows or non-Flatpak Linux
