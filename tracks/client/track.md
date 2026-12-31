# Client track

The repo `hd show` names is the client: RuneLite plugins in the official OSRS Android app (`native/`, `host/`, the APK repack).
A change's branch starts from `origin/main`. Run commands from the harness's root. What git does not hold (the official APK pair,
RuneLite's jars, the Ghidra project) is the store, `~/osrs-plugins-reverse/re`: read it, never write it.

## Work
- `harness/land.py <slug> --check` merges your branch with live and runs the client's `./check` there: lint, build (the devtools
  plugin, the host, the native library, the repack for our server with local sign-in), privacy, apk; about six minutes on a new
  tree. Then it installs that APK on a mobile of its own on the test server, which must sign in and draw the game, and replays your
  scenarios. It refuses a crash or a plugin's exception in the device's log, and, when your change touches what decides the
  hosts the app asks for, any name or remote but the allowed ones: write no criterion for either. `FAIL` lines name what to fix; the logs are in `build/check/` of the worktree it names. Never a build by hand.
- Reversing is the `reverse` skill's: Ghidra `-readOnly` on the store's project. A bulky read (a decompile, xrefs, a dump) goes
  to a `reader` with one question.
- Read `docs/app-telemetry.md` of the client repo in full before a change that touches networking.

## Play it by hand
The test server is the one the client's `replay` in hd.yaml names (`server-of-<name>` in `docker ps`).
- `CLIENT_BUILD=<the worktree --check named>/build/check python3 stack/mobile.py start <name> as <slug>`: one more mobile on it, with
  an account of its own; its `serial` goes to every `osrs-devtools-mobile` call. `stop <name> as <slug>` when done.
- What the server does and sends is the `probe` skill's: `python3 stack/server.py log <name> <regex>`, its source at the commit
  `python3 stack/server.py running <name>` prints.
- Read state with the devtools' data tools; a screenshot only for how something is drawn. Never keyevent BACK in game.

## Scenarios
`on: ["mobile"]`. Steps are devtools calls played in order on an account at its first login, in Lumbridge, each scenario's own, the app as newly installed. A mobile finds only
what is on screen. A step may use a tool, an argument or a `wait_for` condition of the devtools
that your change adds: `hd criteria` names each, so check its spelling there. `wait_for` the state, then a reading step (`get_var`, `get_widget`, `get_client_state`) whose `expect` holds it.

## Rules
- Blocked by the server (it does not serve what the feature needs): `hd new <slug> --track fork --blocks <yours> --title ... --body`
  with the repro: what the client sent, what the server did, the source line that explains it. Hand back `<yours>: filed <slug>`;
  yours waits until the test server runs it. Never work around it in the client.
- A native claim (an offset, a struct field, a hooked function) names the Ghidra address it was read at.
- A fact about the client goes to the client doc that owns it, rewritten, never appended to.
- Privacy: a new outbound host is a stop, reported at once. Never the official app's emulator (Medium_Phone), another run's
  mobile, a push of any ref but your branch, a tag or a release.

## Criteria
Written first, by you, and frozen by `hd criteria` before any code.
- What the change makes the app do is a scenario `on: ["mobile"]` whose reading step's `expect` holds it. What `./check` or the
  replay already refuses (a crash, a plugin's exception, a host that is not allowed, an offset outside its function, a secret in
  the APK) is no criterion.
- scope: one criterion with `paths`, the directories the definition names. A client doc is in them only when the change makes or
  alters a fact it owns: every change writing to one makes each conflict with the next.
- A change to `./check` itself: a scenario cannot show it, so its criteria are `paths` and one `judged` row per broken input
  the check must refuse, each with the tree or file that shows it.
- Nothing else is judged by default; a `judged` criterion names why no program can show it.

## Releases
A release is named by the OSRS build it repacks and a count: `243.3-v1`, then `243.3-v2` when we patch it, and `243.4-v1` for the
next build we reverse. We keep no version number of our own; `hd card` refuses any other tag, and one that is not the next.
A release is the client's package, due once a landed change names it: `feature: release/<tag>`, which a port filed by `tracks/client/official.py` has. A change whose tag is of an older build than live's is a port
that never lands: `land.py <it> --check` checks and plays its head as it is, on a server of its revision; once it is marked and passed, its release is made of that head, and a refusal of that release is yours to mend on its branch. `land.py <package> --check` makes all of it:
its branch at live, or at the port's head, `release-notes.md` from `tracks/client/release-notes.md`, the files, built and played, in `evidence/<package>/assets/`. A run of yours comes only when that was refused: find the
cause, and `hd new <slug> --track client --blocks <the package>` files what mends it. Write no
criterion for what the check or that replay holds. The card names each file by its sha256; the user approves it and
`hd publish` tags and uploads. Never a tag, a draft or an upload by hand. A release's criteria are standing and of its notes
alone (`pr-text` skill): none asks anything of the repo's documents, which a release cannot edit; what a run finds wrong in one
is `hd new`, not a member.
