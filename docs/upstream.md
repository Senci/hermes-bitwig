# Upstream drafts

Nothing here has been sent. These are drafts for the owner, for [zkyron-de/agent-bridge-for-bitwig](https://github.com/zkyron-de/agent-bridge-for-bitwig/issues). Checked 2026-12-25 against 2.2.0 (npm `latest`, tag `v2.2.0`): no existing issue or pull request covered drafts 1 and 2; check again before sending. Blank issues are disabled there, so use the named form.

## 1. Provenance and pinned dependencies (feature request form)

Title: `[Idea] Publish with npm provenance and pin dependencies`

**What should the agent be able to do?**

No new tool; this is about installing the bridge. Agents start it with `npx -y agent-bridge-for-bitwig@<version>`, so whatever npm resolves at that moment runs as the user.

- Publish from GitHub Actions with npm [trusted publishing](https://docs.npmjs.com/trusted-publishers), so releases carry a [provenance attestation](https://docs.npmjs.com/generating-provenance-statements).
- Ship an [`npm-shrinkwrap.json`](https://docs.npmjs.com/cli/v11/configuring-npm/npm-shrinkwrap-json), so `npx` installs the dependency tree you tested. Exact versions in `package.json` alone would not pin transitive packages.

**Why, and how you do it today**

In 2.2.0, pinning the package version does not pin what gets installed: `@modelcontextprotocol/sdk` is `^1.32.1`, `zod` is `^4.6.7`, and the package contains no lockfile. The registry has signatures for 2.2.0 but [no attestation](https://registry.npmjs.org/-/npm/v1/attestations/agent-bridge-for-bitwig@2.2.0).

Also: `package-lock.json` at tag `v2.2.0` still says version `2.1.0`, so refresh it before turning it into a shrinkwrap.

## 2. Clip writes stop on a busy computer (bug report form)

Title: `[Bug] write_clip: "Bitwig shows no note ... to set gain on" under load, although the notes arrived`

- Bitwig Studio 6.1.10 (Flatpak), Arch Linux, Bun 1.5.0, bridge 2.2.0
- Tool: `smoke --write`, and `bitwig_write_clip` with ordinary notes. 2 of 14 writes failed this way while the system load was about 30 to 45 on 12 threads; the same call with `replace: true` then worked.
- Reply: `Bitwig stopped the change part-way: Bitwig shows no note at pitch 36, step 0 (channel 0) to set gain on.` A following `bitwig_read_clip` returned all 4 notes.
- Cause, from the source: `applyNoteOperations` waits a fixed time before the setters run and then requires `NoteOn`. Polling for the note until a deadline would fix it.

## 3. Arranger recording overruns the end by more than half a beat (bug report form)

Title: `[Bug] arrange_launcher_clips records 1.6 to 2.5 beats past the end`

- Same system. Regions of 32 beats ending at beat 64; the exported DAWproject shows clips of 33.6228 beats in one run and 34.3332 in another, with the notes of the extra beats. A 16-beat region became 18.4676. A later recording that starts where the first ends cuts the tail off cleanly.
- Expected: the clips end at the requested beat, or the reply says how far the recording ran.

## 4. The server keeps running after its input closes (bug report form)

Title: `[Bug] MCP server does not exit when stdin closes`

- Same system; the same with `npx`, `bunx` and `bunx --bun`. After `initialize`, closing stdin leaves the process running (checked for 8 seconds); SIGTERM ends it at once. Clients that only close the pipe leave stray processes behind.
