# Upstream drafts

Nothing here has been sent. These are drafts for the owner, for [zkyron-de/agent-bridge-for-bitwig](https://github.com/zkyron-de/agent-bridge-for-bitwig/issues). Checked 2026-12-25 against 2.2.0 (npm `latest`, tag `v2.2.0`): no existing issue or pull request covers either draft. Blank issues are disabled there, so use the named form.

## 1. Provenance and pinned dependencies (feature request form)

Title: `[Idea] Publish with npm provenance and pin dependencies`

**What should the agent be able to do?**

No new tool; this is about installing the bridge. Agents start it with `npx -y agent-bridge-for-bitwig@<version>`, so whatever npm resolves at that moment runs as the user.

- Publish from GitHub Actions with npm [trusted publishing](https://docs.npmjs.com/trusted-publishers), so releases carry a [provenance attestation](https://docs.npmjs.com/generating-provenance-statements).
- Ship an [`npm-shrinkwrap.json`](https://docs.npmjs.com/cli/v11/configuring-npm/npm-shrinkwrap-json), so `npx` installs the dependency tree you tested. Exact versions in `package.json` alone would not pin transitive packages.

**Why, and how you do it today**

In 2.2.0, pinning the package version does not pin what gets installed: `@modelcontextprotocol/sdk` is `^1.32.1`, `zod` is `^4.6.7`, and the package contains no lockfile. The registry has signatures for 2.2.0 but [no attestation](https://registry.npmjs.org/-/npm/v1/attestations/agent-bridge-for-bitwig@2.2.0).

Also: `package-lock.json` at tag `v2.2.0` still says version `2.1.0`, so refresh it before turning it into a shrinkwrap.

## 2. Test result on Bitwig 6.1.10 Flatpak (bug report form)

Send only after the live test; fill every blank. The only form besides feature requests is the bug report, so a pass goes there too.

Before pasting: run in an empty throwaway project with a neutral name (`smoke` prints it), and remove local paths, user names and the token.

Title, if it passed: `[Bug] No bug: test result for Bitwig 6.1.10 (Flatpak)`
Title, if it failed: `[Bug] Bitwig 6.1.10 (Flatpak): ____`

- Bitwig Studio version: 6.1.10
- Bitwig display language: ____
- System and Node.js versions: ____ (distribution, Flatpak), Node.js ____
- Agent: ____
- Tool: ____ (the failing tool, or `smoke --write` if all passed)
- Tool input: ____ (command: `npx -y agent-bridge-for-bitwig@2.2.0 smoke --write`)
- Reply or error:

```text
____ (full smoke output)
```

- What you expected, and what Bitwig shows: ____ (your README lists 6.1.7 as tested; say what passed or differed on 6.1.10, and whether the "Smoke test" track was removed)
- Controller Script Console: ____
