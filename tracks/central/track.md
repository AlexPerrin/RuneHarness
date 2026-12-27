# Central track

The repo `hd show` names is our fork of OpenRune/OpenRune-Central-Server: accounts, sessions, sign-in, the world link,
`jav_config.ws`, `worldslist.ws`. The game server runs it in its own process, built from the commit its `stack.lock` names. In it
`origin` is upstream and `fork` ours. A change's branch starts from upstream `main` and stays on it; our sign-in is on `fork/staging`
alone, so a change to what upstream does not have starts from the `fork/dev/` branch that holds it.
Run commands from the harness's root.

## Work
- `harness/land.py <slug> --check` merges your branch with live and builds and tests every module; then it builds, checks and boots
  the test server with that Central and plays your scenarios there. `FAIL` lines name what to fix. Never gradle in a clone.
- To play it by hand: as the server's track (`tracks/fork/track.md`, "Play it by hand"), with the server's tree the `--check` printed last.

## Rules
- No comments, no KDoc. A config key is in `CentralConfig.kt` with a YAML path and an env alias, and in the example config.
  Commit subjects `feat:` or `fix:`.
- What a client holds, and an account's data, outlive a restart: every deploy of live is one.
- Never write on GitHub: Central's upstream PRs are held until the user's word, so a change has no `feature:`.
- A login refusal, ban or lock page: never its top button, which opens runescape.com.

## Criteria
Written first and frozen by `hd criteria` before any code. What a client can see is a scenario on a client, as the server's track
writes them. What only the server's side shows (a forged token refused) is a test of the module, which the criterion names; a test
is written for a rule with several cases. scope: one criterion with `paths`.
