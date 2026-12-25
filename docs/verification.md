# Verification

What was run, and the result. Live results come with M0 ([plan](plan.md#m0-live-spike)); until then nothing here says that anything works in Bitwig.

## Without Bitwig, 2026-12-25

Commit `298f04f`, Hermes Agent 1.1.1, agent-bridge-for-bitwig 2.2.0, Arch Linux.

| Check | Result |
|---|---|
| `python -m pytest` | 272 passed; [CI](https://github.com/Senci/hermes-bitwig/actions/workflows/test.yml) passed on Python 3.11 and 3.14 |
| `hermes plugins validate plugin` | Exit 0, security scan "safe" |
| `hermes plugins doctor plugin --ci` | Exit 0 |
| Generated `project.xml` and `metadata.xml` against the DAWproject 1.0 schemas (`xmllint --schema`, part of the tests) | Valid |
| `hermes plugins install Senci/hermes-bitwig/plugin --no-enable`, then `enable`, in a throwaway profile | Installed and enabled |
| Fresh session, "Which Bitwig project is open?", Bitwig closed, dummy secret | The agent called the bridge, got its time-out and said that Bitwig is not running |
| Fresh session, brief [new-song-file](../tests/briefs/new-song-file/brief.md), file part only | `compare expected.json <file>`: exit 0, "No differences" |

Both sessions used Claude Opus 5.6 at medium effort.

## Not yet tested

- Everything in a running Bitwig: the bridge on 6.1.10, live edits, Arranger recording, opening a generated file, reading a 6.1 export
- The briefs new-song-live and edit-existing, and the live part of new-song-file
- The bridge's `setup` and `smoke` commands
