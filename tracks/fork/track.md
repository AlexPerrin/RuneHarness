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
- Formatting: fix what `lint/formatting` names as ktfmt would.

## Play it by hand
The last line of a `--check` that passed names the tree; one its scenarios refused printed it first.
- `python3 stack/server.py up <slug> <tree>`: its server, a fresh database, live's rates. `log <slug> <regex>`; `resume <slug>`
  restarts it on its database; `down <slug>`. Quests are `respect-progress`; `assume-completed` as a third argument skips them.
- `python3 stack/desktop.py start <slug> [admin]`: one more desktop, logged in; it prints the `port`, `<n>-<key>`, every
  `osrs-devtools-desktop` call takes, and a script's own (`stack/desktop_login.py` `call`): no other names it. A member, or an administrator who can use commands (`::tele`, `::item`). `stop <slug>`: all.
  On a server not named after your change (`live`) both end in `as <slug>`: yours alone, gone with your run.
- `python3 stack/mobile.py start <slug> [admin]`: our Android app, a player or an administrator; its `serial` goes to `osrs-devtools-mobile`. `stop <slug>`.
- Read state with the devtools' data tools; a screenshot only for how something is drawn. Take down what you brought up.

## Scenarios
A scenario proves what the change adds, once, by the shortest way to it: `on` admin (`mobile_admin` on a phone), `::tele` beside the target, wait for the tile,
act. No scenario travels, unless travel is the change, and no two prove the same thing. Steps are devtools calls played in order on
a new account at its first login, in Lumbridge. `interact_npc` finds only what is loaded, on mobile only what is on screen; prefer a target that stands still; `wait_for` the state, then a reading
step (`get_dialogue`, `get_inventory`, `get_var`) whose `expect` holds what is said or held. The text is the source's, its line
breaks left out.

## Rules
- Game behaviour is the official game's (`accuracy` skill): RSProx recordings and the wiki first. What differs is fixed, never
  recorded as a quirk; what the server cannot do is `hd ask`.
- Upstream's AGENTS.md and CONTRIBUTING.md on `origin/main` hold. No comments, no KDoc. No tests but the dupe tests of an
  item-moving flow (`dupes` skill), a rule with several cases, or one a reviewer asked for. Commit subjects `feat:` or `fix:`.
- For a change with a `feature`, `land.py` refuses on its own lines, outside tests: a gameval name put together, `getReverseMapping`, a
  Player or Npc a field keeps past a call, a name still `-1` that live has numbered (its line gives the number to write). Before
  `hd ready`, read AGENTS.md for what it does not see: a name built out of variables alone (`base + suffix`, `joinToString`); an
  entity kept by a class of a file the change leaves alone, a `by lazy`, a lambda or a timer; and whether an allowed form
  (`finally`, `worldQueues.add`, `isSlotAssigned`, `WeakHashMap`) drops the entry on every way out, as it only sees that one is there.
- State in varbits and varps, game data in the cache, symbols and never raw ids. The official id when the cache has one
  (`gameval_search`); else a new name of ours written `-1`, never a number: `land.py` numbers it in the merge, there and at the landing, and two
  changes that add to one `gamevals.toml` do not conflict.
- Theirs wins: before writing, `gh pr list -R OpenRune/OpenRune-Server --state all --search <x>`. Never write on GitHub.
- A login refusal, ban or lock page: never its top button, which opens runescape.com.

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
