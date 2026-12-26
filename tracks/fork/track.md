# Server track

The repo `hd show` names is the test server, our fork of OpenRune/OpenRune-Server. In it `origin` is upstream and `fork` ours.
A change's branch starts from upstream `main` and stays on it: `land.py` merges it with live, and its feature's package later
applies the same commits to upstream. Run commands from the harness's root.

## Work
- Search with `git grep <pattern> -- ':!.data/raw-cache' ':!content/drops'`.
- `./check` runs only through `harness/land.py <slug> --check`, on your branch merged with live: lint, cache, symbols, build, the
  touched modules' tests, boot, then the scenarios on real clients, about ten minutes on a new tree. `FAIL` lines name what to
  fix, the logs are in `build/check/` of the worktree it names. Never gradle in a clone.
- Formatting: fix what `lint/formatting` names as ktfmt would.

## Play it by hand
The last line of a `--check` that passed names the tree; one its scenarios refused printed it first.
- `python3 stack/server.py up <slug> <tree>`: its server, a fresh database, live's rates. `log <slug> <regex>`; `resume <slug>`
  restarts it on its database; `down <slug>`. Quests are `respect-progress`; `assume-completed` as a third argument skips them.
- `python3 stack/desktop.py start <slug> [admin]`: one more desktop, logged in; it prints the `port` every
  `osrs-devtools-desktop` call takes. A member, or an administrator who can use commands (`::tele`, `::item`). `stop <slug>`: all.
- `python3 stack/mobile.py start <slug>`: our Android app; its `serial` goes to `osrs-devtools-mobile`. `stop <slug>`.
- Read state with the devtools' data tools; a screenshot only for how something is drawn. Take down what you brought up.

## Scenarios
A scenario proves what the change adds, once, by the shortest way to it: `on` admin, `::tele` beside the target, wait for the tile,
act. No scenario travels, unless travel is the change, and no two prove the same thing. Steps are devtools calls played in order on
a new account at its first login, in Lumbridge. `interact_npc` finds only what is loaded, on mobile only what is on screen; prefer a target that stands still; `wait_for` the state, then a reading
step (`get_dialogue`, `get_inventory`, `get_var`) whose `expect` holds what is said or held. The text is the source's, its line
breaks left out.

## Rules
- Game behaviour is the official game's (`accuracy` skill): RSProx recordings and the wiki first. What differs is fixed, never
  recorded as a quirk; what the server cannot do is `hd ask`.
- Upstream's AGENTS.md and CONTRIBUTING.md on `origin/main` hold. No comments, no KDoc. No tests but the dupe tests of an
  item-moving flow (`dupes` skill), a rule with several cases, or one a reviewer asked for. Commit subjects `feat:` or `fix:`.
- State in varbits and varps, game data in the cache, symbols and never raw ids. The official id when the cache has one
  (`gameval_search`); else a name of ours written `-1`, never a number: `land.py` numbers it in the merge, there and at the landing, and two
  changes that add to one `gamevals.toml` do not conflict.
- Theirs wins: before writing, `gh pr list -R OpenRune/OpenRune-Server --state all --search <x>`. Never write on GitHub.
- A login refusal, ban or lock page: never its top button, which opens runescape.com.

## Standing criteria
A dialogue alone (an npc's lines and options, as a wiki transcript has them): `stack/dialogue.py`'s scenarios and scope, nothing
judged; what a way ends in (a shop opens) is a reading step added to its scenario. A shop's stock: `stack/shop.py`'s
scenario. Every other change:
- scope: `paths`, the modules and data files the definition names; never judged. No test directory is in them unless a
  criterion asks for that test (a dupe test, a rule with several input cases, a reviewer's request): with the lint's refusal of
  an added comment, that is all of style, which is no criterion.
- accuracy: each rule matches its source in game, and only what no scenario's `expect` can hold is judged.
- no-raw-data, playable: the `qa-server` skill's.
- dupes, where items move: the `dupes` skill's.
- A package: one feature on upstream `main`, nothing unrelated, every claim of its texts true of its head (`pr-text` skill).
