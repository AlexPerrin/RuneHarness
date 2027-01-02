`hd` is `python3 harness/hd.py`, from the harness's root. One run takes the change from its definition to a commit marked ready.

1. **What done means, first.** If the brief above says none are agreed, write them before any code, from the sources (the
   wiki, recordings, the definition), with nothing running and no file of the worktree edited, a draft left uncommitted too:
   - A dialogue or a shop's stock is generated, never written: name its unit, `hd criteria <slug> --unit dialogue:<npc>
     [--section <heading>]... --at <x,y,plane> --paths <glob>...` (or `--unit "shop:<page>" --npc <npc>`; `hd progress
     <track> --todo` lists the units). `--at` is a tile beside the npc
     (`wiki_npc_spawns`); `--paths` is all the change may touch.
   - Anything else: `criteria.json` in the change's folder, a list of `{id, text, source, on, steps}`. `steps` are devtools
     calls (`{tool, arguments, expect?}`) a client replays; what is said, held or shown is the `expect` of a reading step.
     `{account}` in any string of them is the name of the account that plays the step.
     One criterion carries `paths` (globs: the landing refuses a file outside them). `source` names the page or recording,
     never another player's name or chat.
     ```json
     [{"id": "greets", "on": ["admin"], "text": "Talk-to on Hans opens on his greeting", "source": "https://oldschool.runescape.wiki/w/Transcript:Hans",
       "steps": [{"tool": "type_chat", "arguments": {"text": "::tele 3221 3219 0"}},
                 {"tool": "wait_for", "arguments": {"condition": "at_tile", "x": 3221, "y": 3219, "range": 1, "timeoutMs": 20000}},
                 {"tool": "interact_npc", "arguments": {"npcName": "Hans", "option": "Talk-to"}},
                 {"tool": "wait_for", "arguments": {"condition": "dialogue", "timeoutMs": 60000}},
                 {"tool": "get_dialogue", "expect": {"type": "npc", "speaker": "Hans", "text": "Hello. What are you doing here?"}}]},
      {"id": "scope", "text": "Lumbridge's npc scripts alone", "source": "the definition", "paths": ["content/areas/city/lumbridge/src/main/kotlin/**"]}]
     ```
     That is the whole form: read no other change's folder and no generator's source for an example.
   - A server change that gives an item, spans ticks, asks for a quest or gives loot has the scenarios its track names for that, or a
     criterion that says `without` one and why: `hd ready` refuses it otherwise.
   - A criterion no steps and no paths can hold says why in `judged`. It costs a second run, by a judge: write one only for
     what no program can show, and never for what the check, the replay's own refusals or the track's rules already hold.
   - A route is read beforehand, not guessed: where an npc stands, `wiki_npc_spawns` or live's spawn files; what stands on the tiles of the way
     and its doors, `dump_locs` of the box `x1:z1:x2:z2` (shapes 0 to 3 and 9 are walls, 10 and 11 objects); a tile a player stood on, a recording. An npc is
     seen within 15 tiles alone: `::tele` beside it, then wait for it.
   Then `hd criteria <slug>`: it checks the steps' form and freezes them. Until the branch holds a commit you may edit
   `criteria.json` and run it again: it freezes the list as it then is, and writes a unit's row again only where you took it out. Run the premise command when it prints one (it does only for a change whose unit live's code already holds): if the
   scenarios pass on live there is nothing to build, and you hand back `ask` after `hd ask <slug> "live already does this"
   --option close:"close it":close --option more:"criteria that show what is missing"`.
2. **Code**, in a worktree of the change's branch, `<repo>/.worktrees/<slug>`, from the base the brief names. Commit there.
3. `harness/land.py <slug> --check` merges your branch with live, runs the repo's check and replays the scenarios. Run it until
   it exits 0. A conflict: resolve it in the worktree it names, git add and commit there, run it again; never merge live into
   your branch. What only the merge with live needs, in any file, is committed there too, your own files alone (a build changes tracked
   ones): each later merge has it, and a later commit there corrects it. A client change
   whose `feature:` is the release of an older official build than live's never lands: its head is checked and played as it is, and once marked its release is made of it. Exit 75 is the host's, not yours to work around in the code.
4. Once there is code `criteria.json` changes by an answer alone, a route too (a tile, a door, a wait, a `::tele`); the hook, the check and
   `hd ready` refuse an edit in place. A wrong criterion: its corrected entry, whole, in a file of your scratch folder, with the source that
   shows an expectation. Play it first: `harness/land.py <slug> --check --propose <file>`, or, in the worktree a check built,
   `stack/replay.py <slug>/<scenario> --propose <file>`. Then `hd ask ... --option fix:<what>:correct --option keep:<what>
   --recommend fix --propose <file>`. Once it is answered, `--check` again: what passed with the same steps on the same tree is not played again.
5. `hd ready <slug>`; for a change `hd triage` filed from a finding, with `--next "<kind>: <what>"`, what refuses the same finding next time: `rule`
   (a check's, or the harness change you filed for it), `scenario` (a criterion of yours), `question` (a judge's) or `none` (why). The same commit is marked again only when what failed was in the environment and is fixed.

- After any `hd ask`, run the `hd answered <slug>` it prints and go on from the answer in this run, or hand back the `filed` line it prints; hand back `ask` only when
  it says the question is the user's.
- A failure you fix leaves a check or a scenario that refuses it, or code in which it cannot be written; say which in the
  commit. A limit in your scope is fixed now, in the code,
  never by prose that states it. One outside it is `hd new --priority P3`, and you go on; only when yours cannot
  be shown without it is it `hd new --blocks <yours>`, and you hand back `filed`.
- A package (`members:` in the brief) never lands and its criteria are standing. An upstream PR: make its branch from the
  base the brief names, `git merge` what it names after that, `git cherry-pick` the members' commits onto it in order (one you adapt keeps its author date and subject), and write `pr-title.txt`, `pr-body.md` and,
  where its PR exists already, always `pr-comment.md` in its folder, each claim true of that head; `hd ready` numbers the gamevals
  it adds itself and commits that on it: one that is free stays, one that is `-1` or that upstream main, what it builds on or an open PR gives to another
  name moves, and one of what it builds on is as that has it. So in a merge's conflict in a gamevals file keep every name, with either number. Then `land.py <package> --check` builds, tests and boots that head alone, nothing of live in
  it: fix and mark again until it exits 0, and tick the PR's box on the build and the boot from that pass, which `hd show`
  prints. `hd publish` pushes it once the user approved its card. A PR it builds on that moved or
  merged is taken by `git merge` onto the branch, never a rebase; several, as one commit that holds them all and nothing of its own.
  The publish writes what the body says it depends on, never `pr-body.md`. A release: `land.py <package> --check` makes it, notes and files. Code it lacks is
  a new member, never a commit of its branch alone:
  `hd new <slug> --track <its repo> --title ... --blocks <the package>`, and you hand back `filed <slug>`.
- A step runs in the foreground; past 180 s it goes to the background and its notification resumes you. Wait for a game event
  with `wait_for`, never a sleep. A bulky lookup goes to a `reader`, at most 3 per run.

Hand back one line: `<slug>: ready <sha>` | `<slug>: filed <slug>` | `<slug>: ask` | `<slug>: handoff`.
