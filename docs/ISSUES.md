# Issues

- **A run binds to a change that does not exist.** `harness/hook.py` binds a run on its first `hd show <name> <mode>`
  without checking the name, so a run that mistypes its slug can hand back only under the typo, the real change counts no
  run and what it wrote there is not committed. `hd new --track harness` is refused too, so a harness defect cannot be
  filed as a change. Fix: bind only a change that exists; accept the harness track, or name this file as its place.

- **Some mobiles' account names are refused by Central.** `mobile_login.Login` names the account from a sha1 of the
  server's and the run's name, and Central answers 401 to every name tried that holds `a55` (hda55b6f2em; hda54b6f2em is
  taken), so such a run can never sign in. Why was not read in Central's source (a name filter is the guess). Fix: derive
  the name from an alphabet that spells nothing.

- **A release APK cannot be signed in by `stack/mobile.py`.** It is not debuggable, so its sign-in cannot be seeded, and
  `start <name> browser` waits for ever on Chrome's first-run screen, which `mobile_login.step` does not know. Fix: tap
  "Use without an account" there, or have the prepared AVD show no first run. Also, `adb root` drops the reverses.

- **An answered request to correct criteria starts no criteria run.** `hd ask` has no effect for it, so after
  `hd answer` the list calls for dev code, whose changed expectations `hd ready` refuses against the answer's own commit.
  The orchestrator spawns the criteria run by hand. Fix: an effect that makes `criteria` the change's next step.

- **A client tree already checked cannot be replayed again.** `land.py`'s `once()` skips the client's `./check` on a
  tree that passed, but `worktree()` makes the check worktree afresh, so the `build/check/client.apk` that
  `stack/client_replay.py` plays is gone and `--check` exits 75 (seen when a scenario was edited after its tree was
  checked). Removing `state/ok/client/<tree>` rebuilds it once. Fix: keep what a replay plays with the passed mark, or
  rebuild when it is missing.

- **Feature proposals for the held cards' changes are not yet asked.** Once h-feature-prs ships, each proposed bundle
  is one `hd ask` on its first change with an option `feature <branch> <slug…>` for the user: session reliability
  (server-reconnect, server-resumed-session-logout, live-session-drops-after-login); Central auth with its server
  sister (central-token-login-op, central-embedded-jav-config, central-game-session, central-sign-in-first-account,
  server-token-auth); friends (fork-presence-push-not-delivered, fork-private-filter-reverts-at-login,
  fork-friend-add-updates-list, central-friend-del-no-offline-push); world switcher (server-world-switcher). The open
  PRs #408, #354, #367, #450 already carry their features (feat/hunter, content/cannon, content/goblin-diplomacy,
  content/server-training-bow); fork-staging-merges-main-242 keeps a dead `upstream:` key (edited in the live checkout).
- **An absent ledger is created silently.** `store` opens `state/hd.db` and runs the migrations on an empty file, so an
  orchestrator started in a checkout without the ledger planned every change from nothing: 5 dev runs of changes long
  landed, a staging deploy. Root cause: a missing ledger is indistinguishable from a first start. Fix: create the ledger
  only by an explicit command (`hd init`); every other command refuses a missing `state/hd.db`.
