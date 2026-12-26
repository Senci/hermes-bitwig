# Working on hermes-bitwig

Read first: [goal](docs/goal.md) (what must be true), [plan](docs/plan.md) (how; wins over research), [research](docs/research.md) (evidence and unknowns). Before working in Bitwig, also read the [owner's preferences](docs/preferences.md).

## Boundaries

- Never generate or edit `.bwproject` files directly. Never overwrite an existing file. The only exception is Bitwig's own Save, when the user asks for it.
- Public controller API and open formats only. Nothing derived from Bitwig's private internals.
- Test only in throwaway projects. Do not open or change a user's songs without the owner's approval.
- No committed binaries. Pin every download.
- Reuse before building, and choose the simplest thing that passes the acceptance check.

## Roles

- One lead splits the work, integrates and commits. Workers do not commit or push.
- Each lane owns the paths listed in the plan. Lanes that run at the same time never share a file.
- Sonnet 5.6 does research and summaries, Opus 5.6 everything else. Effort is medium to xhigh; the plan sets it per lane.
- A worker reports files changed, checks run with their results, assumptions, and what is untested.

## Review

The [review gates](docs/plan.md#5-review-gates) say what blocks a merge. In short: a finding needs a reproduction or a file and line, there are two rounds at most, and other lanes keep going.

The owner approves releases, catalog submission, reliance on private internals, and anything touching existing songs. Issues and pull requests to other projects are drafts until the owner sends them.

## Evidence

- Say "verified" only for what you ran or read in a primary source, "reported" for others' claims, "unknown" otherwise.
- Live results name the Bitwig version, the install type and the exact command.

## This repository is public

No secrets, local paths, user or song names, licence data, or session logs, in files or commit messages.
