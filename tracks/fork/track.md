# Server track

The repo `hd show` names is the test server, our fork of OpenRune/OpenRune-Server. In it `origin` is upstream and `fork` ours.
A change's branch starts from upstream `main` and stays on it: `land.py` merges it with live, and its feature's package later
applies the same commits to upstream. Run commands from the harness's root.

## Work
- Search with `git grep <pattern> -- ':!.data/raw-cache' ':!content/drops'`.
- The official game's recordings, decoded to text: `~/osrs-plugins-reverse/re/ref/rsprox/txt/*.txt`. Its clientscripts, decompiled, one `.cs2`
  each, with our packs' own and without those they replace: `state/clientscripts/live/` (the last `/` too: it is a link), of the tree the live server
  runs. No other folder is to be searched for them.
- `./check` runs only through `harness/land.py <slug> --check`, on your branch merged with live: lint, cache, symbols, build, the
  touched modules' tests, boot, then the scenarios on real clients, about ten minutes on a new tree. `FAIL` lines name what to
  fix, the logs are in `build/check/` of the worktree it names. Never gradle in a clone.
- `harness/land.py <package> --check` runs the same stages on a package's head alone, and upstream's gameval jobs; no scenarios.
- Formatting is not yours to do: `--check` first commits on your branch, in your worktree, what your files lack of upstream's (its ktlint, `stack/ktlint.py`).

## Play it by hand
The last line of a `--check` that passed names the tree; one its scenarios refused printed it first.
- `python3 stack/server.py up <slug> <tree>`: its server, a fresh database, live's rates. `log <slug> <regex>`; `resume <slug>`
  restarts it on its database; `down <slug>`. Quests are `respect-progress`; `assume-completed` as a third argument skips them.
- `python3 stack/desktop.py start <slug> [admin]`: one more desktop, logged in; it prints the `port`, `<n>-<key>`, every
  `osrs-devtools-desktop` call takes, and a script's own (`stack/desktop_login.py` `call`): no other names it. A member, or an administrator who can use commands (`::tele`, `::item`). `stop <slug>`: all.
  On a server not named after your change (`live`) both end in `as <slug>`: yours alone, gone with your run.
- `python3 stack/desktop.py again <slug> <port> [admin]`: that desktop at a first login again, as each scenario finds it; it prints the port, which may be another.
- `python3 <the harness's root>/stack/replay.py <slug>/<scenario>...`, run in the worktree `--check` named: those scenarios as the landing plays them, on a server and clients of their own.
- `python3 stack/mobile.py start <slug> [admin]`: our Android app, a player or an administrator; its `serial` goes to `osrs-devtools-mobile`. `stop <slug>`.
- Read state with the devtools' data tools; a screenshot only for how something is drawn. Take down what you brought up.

## Scenarios
A scenario proves what the change adds, once, by the shortest way to it: `on` admin (`mobile_admin` on a phone), `::tele` beside the target, wait for the tile,
act. No scenario travels, unless travel is the change, and no two prove the same thing. Steps are devtools calls played in order on
an account at its first login, in Lumbridge, each scenario's own: nothing of another is held, worn, open or in a varbit, so none resets it. What one leaves in the world (a trap, an item
on the ground, a shop's stock) the next does find: leave it at a tile no other uses. `interact_npc` finds only what is loaded, on mobile only what is on screen; prefer a target that stands still; `wait_for` the state, then a reading
step (`get_dialogue`, `get_inventory`, `get_var`) whose `expect` holds what is said or held. The text is the source's, its line
breaks left out.

`hd ready` refuses a change whose own lines ask one of these and whose scenarios do not show it, so write them with the criteria; one scenario may show several:
- it gives an item: `get_inventory` expecting `"itemCount": 28`, the act, then a reading of every item, held or dropped;
- it sells an item for coins: the same with the price held too, its last reading of what the player is told (`get_dialogue`, `get_chat_history`, `get_widget`);
- it takes an item, waits and has more to do, or makes for a player a region, an instance, an npc, a controller or a lasting loc: the act, then in the middle the step
  `{"tool": "relog"}` (the client logs out and in again), then what the player has and what is left behind; the same with `::tele` away;
- it asks for a quest: one criterion with `"quests": "respect-progress"` and one with `"quests": "assume-completed"`, played on a server of that mode;
- it gives loot: `get_script_history` of the loot tracker's script (7197 and 7198, or 7191 to 7194), on a desktop. The replay itself refuses one sent before the inventory.
A case that does not apply is a criterion `{id, text, source, "without": "full|sale|logout|teleport|quest|loot"}`, its text saying why.

## Rules
- Game behaviour is the official game's (`accuracy` skill): RSProx recordings, then the cache, then the wiki. What differs is fixed, never
  recorded as a quirk; what the server cannot do is `hd ask`.
- Upstream's AGENTS.md and CONTRIBUTING.md on `origin/main` hold. No comments, no KDoc; a guess
  alone has one line where the code makes it, `// UNVERIFIED: <what> (<basis>)`, `#` in TOML; one in `.data/raw-cache` or an `npcs.toml` has
  it at the code that uses the data, else only its place in the PR's list of guesses. No tests but the dupe tests of an
  item-moving flow (`dupes` skill), a rule with several cases, or one a reviewer asked for. Commit subjects `feat:` or `fix:`.
- For a change with a `feature`, `land.py` refuses on its own lines, outside tests: a gameval name put together, `getReverseMapping`, a
  Player or Npc a field keeps past a call, a name still `-1` that live has numbered (its line gives the number to write), `by lazy`, a weighted
  roll of its own for items (the drop table system rolls them), a `mapOf` of gamevals to constants outside a pack, a line added to `docs/quirks.md`,
  a comment in `.data/raw-cache` or an `npcs.toml`, a number there for a param that takes a gameval, a pack without a `PluginPack`, a document in a content module, an enum by its number, a shop
  opened at rates in Kotlin (they are its npc's params), a pass over every npc or loc type, a `startup()` that returns where a definition is missing, a diary's own progress, a constant not in
  `SCREAMING_SNAKE_CASE`; and in tests too, `by lazy`. Before
  `hd ready`, read AGENTS.md for what it does not see: game data in a list, a `when` or an enum class (the cache's, or the pack's); a name built out of variables alone (`base + suffix`, `joinToString`); an
  entity kept by a class of a file the change leaves alone, a `by lazy`, a lambda or a timer; and whether an allowed form
  (`finally`, `worldQueues.add`, `isSlotAssigned`, `WeakHashMap`) drops the entry on every way out, as it only sees that one is there.
- The replay refuses what our server says on a desktop in another form than every recording that has the same words (line breaks, box, message type, expression, zoom), and a message or an
  animation without the sound or spotanim that always comes with it: its line names the recordings. Do as one of them does.
- State in varbits and varps, game data in the cache, symbols and never raw ids. The official id when the cache has one
  (`gameval_search`); else a new name of ours written `-1`, never a number: `land.py` numbers it in the merge, there and at the landing, and two
  changes that add to one `gamevals.toml` do not conflict.
- Theirs wins: before writing, `gh pr list -R OpenRune/OpenRune-Server --state all --search <x>`. Never write on GitHub.
- A login refusal, ban or lock page: never its top button, which opens runescape.com.

## A revision bump
Upstream main at a new revision is refused by `land.py --from` and becomes a change, `fork-revision-<rev>`. The check builds the RSProt the
tree names and the new revision's cache, `land.py` numbers our ids around upstream's, and the key pair (`state/key`) and the prepared phone
hold for every revision. What is left, in this order:
1. **The client's port**, `client-port-<build>`, which needs no server to be built and is filed once Google Play serves the build (`tracks/client/official.py`): wait for its APK: `hd ask
   <yours> ... --option "built:client-port-<build> has built its APK" --recommend built`, answered once it has. Its run maps and ports the official build
   (`docs/protocol/README.md` 2 to 4) and builds it with `land.py client-port-<build> --check`, whose replay exits 75 while the live server is of the old
   revision; it then waits for yours: `hd ask client-port-<build> ... --option "server:lands after the server:dep fork-revision-<rev>" --recommend server`.
2. **The desktops**, a harness change that `--blocks` yours: in `stack/desktop.py`, `RUNELITE` gains the revision's commit (the `gameRevision` rows of
   archive.rsprox.net/runelite/index.json), and `RSPROX` moves to a blurite/rsprox commit that has `protocol/osrs-<rev>` when its own has none.
3. **RSProt's Android module**, from the port's tables (`docs/protocol/README.md` 5), in `~/src/rsprot`: the branch `android/<rev>`, from the blurite/rsprot
   commit that published the version upstream main names. Each version is a commit whose `build.gradle.kts` states it, `<upstream's>.<n>`, with the tag
   `android-<version>`; push the branch and the tag to its remote `fork`, never to `origin`. A tag never moves: a fix is the next version.
4. **The server**: your branch starts at upstream main, not at the commit the brief names, so its check and its landing
   replay every landed change. Its merge conflicts where live pins RSProt: in the worktree `--check` names, `gradle/libs.versions.toml`
   takes your version and `osrs-<rev>-android`; what else of live the new revision breaks is fixed. A FileStore that cannot read the new cache is a filestore
   change that `--blocks` yours. Your scenarios are `on: ["desktop"]`: until the port lands, the phones' own APK is of the old revision.
5. **Both together**, before `hd ready`: `stack/server.py up <yours> <tree>`, then `CLIENT_BUILD=<the port's --check worktree>/build/check python3
   stack/mobile.py start <yours>`: the app logs in, walks, talks, fights and trades. What it reads wrong is the module's next version. Once yours runs live, the port's
   check plays there and it lands. A client of the old revision still to be released needs its server: the last of staging on it, on a local branch `revision/<old>`.

## Criteria
Written first, by you, from the sources (`accuracy` skill), and frozen by `hd criteria` before any code.
- A dialogue alone (an npc's lines and options, as a wiki transcript has them) and a shop's stock are generated: `hd criteria
  <slug> --unit dialogue:<npc> --at <x,y,plane> --paths <the area's npc scripts>`, or `--unit "shop:<page>" --npc <npc>`. To add what a
  way ends in (a shop opens) as a reading step, print the scenarios with `python3 stack/dialogue.py <npc>` into `criteria.json`,
  add the step, then `hd criteria <slug>`.
- Every rule of the source is the `expect` of a scenario's reading step: what is said, held, shown, a varbit's value.
- scope: one criterion with `paths`, the modules and data files the definition names. A test directory is in them only for the
  dupe tests of an item-moving flow (`dupes` skill), a rule with several input cases, or a reviewer's request.
- Where the change is something a player does, one scenario does it `on: ["desktop"]`, as an ordinary player with no command.
- Nothing is judged by default. A `judged` criterion is for what no client can read and no path can hold (how something is
  drawn, a rule over the whole diff); it names why, and a judge run reads it.
