# Goal: hermes-bitwig

Build `hermes-bitwig`, a public MIT plugin for Hermes Agent 1.1+. It lets the agent write and edit songs in a running Bitwig Studio 6.1 through the public controller API, and generate new songs as DAWproject files that the user opens in Bitwig. Reuse existing MIT projects before writing code.

The development build also compares authorized offline audio exports without live access. See the [audit scope](audio-audit.md).

v0.1 can:

- be set up on Linux (Flatpak) from the README, with one manual step in Bitwig's controller settings
- name the open project before changing it
- create tracks, add instruments, write and edit Launcher clips and scenes, set levels, and read every change back
- record Launcher clips into the Arranger (existing Arranger clips cannot be edited directly)
- turn a song description into a new DAWproject file with tempo, markers and arrangement, and summarise an exported one

Boundaries:

- never generate or edit `.bwproject` files directly or overwrite existing files; trigger Bitwig's own Save only when the user asks
- no dependency on Bitwig's private internals
- no binaries, secrets, personal data or local paths in the repository
- touch an existing song only with the user's consent and a saved copy
- documentation separates tested, reported and unknown
- releases and catalog submission need the owner's approval

Done when:

1. `hermes plugins validate`, `hermes plugins doctor --ci` and all tests pass on a clean clone
2. generated files validate against the official DAWproject schema and open in Bitwig
3. fresh Hermes sessions complete three briefs in throwaway projects (new song live, new song by file, edit of an existing song), and a script finds no difference from the song description beyond the documented limits
4. the README states tested versions, limits and network exposure, and a release candidate awaits the owner's decision
