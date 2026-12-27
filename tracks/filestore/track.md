# FileStore track

The repo `hd show` names is our fork of OpenRune/OpenRune-FileStore: the library that reads and packs the game's cache. The game
server is built with the commit its `stack.lock` names. In it `origin` is upstream and `fork` ours. A change's branch starts from
upstream `main` and stays on it. Run commands from the harness's root.

## Work
- `harness/land.py <slug> --check` merges your branch with live and builds and tests every module on JDK 17 with the live server's
  cache; then it publishes them, builds, checks and boots the test server with them and plays your scenarios there. `FAIL` lines name
  what to fix. Never gradle in a clone.
- To play it by hand: as the server's track (`tracks/fork/track.md`, "Play it by hand"), with the server's tree the `--check` printed last.

## Rules
- The format is the official cache's: what is packed reads back as the client reads it. No comments, no KDoc. Commit subjects
  `feat:` or `fix:`. Never write on GitHub.

## Criteria
Written first and frozen by `hd criteria` before any code. What a client can see is a scenario on a client, as the server's track
writes them; what only the files show is a test of the module, which the criterion names. scope: one criterion with `paths`.
