# Procedures

The map of routine work: every step from planning to live, who performs it, what in the harness implements it, which layer
decides it, and what it cost in logged runs. Read it to find a step done twice, a step an agent does that a program could, and
a step that costs more than what it decides. docs/PROBLEM.md says what the workflow is for; docs/ARCHITECTURE.md how each part
is built.

Layers, cheapest and most certain first: **code** (the mistake cannot be made), **check** (a program refuses it), **replay**
(the built thing is played), **prose** (an agent reads and judges).

Figures are from `python3 harness/kpi.py --since <time> --json` over the v10 trials on the private copy, 2026-12-26, and,
in routine H and section 5, over the driven repos since. Tokens are
weighted (input 1, cache write 1.25, cache read 0.1, output 5). Add a row to a log when a routine is run again; add a line to
the register when a row shows a redundancy.

## 1. The steps

| id | step | performed by | implemented in | layer |
|---|---|---|---|---|
| C3a | A filed scope gains the spawn folder when live places none of the unit's NPCs | `hd` | `hd.py criteria`: the repo's `spawns`, a read of live's tree | code |
| P0 | The definition of done is revised from the sources; an analysis adds a unit or splits one | `hd define`, a run | `hd.py define`; the repo's `define` (`stack/define.py`: wiki, cache, the folder of RSProx recordings); `changes/definition/<repo>.json`; `hd progress` counts it | code |
| P0a | What stands between each undone unit and done, with nothing run: filed, measure, upstream, build, place, steps, source | `hd progress --gaps`, `--todo <gap>` | `facts.gap`: the definition, the open changes' units, `facts.held` of live and of upstream main | code |
| P0b | Every unit live's code handles and a program writes whole is filed at once, for C5 to play | `hd measure <track>` | `hd.py measure` | code |
| P1 | A goal is planned into changes | dev run, mode `plan` | `hd show <slug> plan`; `.claude/agents/dev.md`; each change by `hd new` | prose |
| P2 | A change is filed: track, priority, definition, what it waits for; with a generator's flags, its criteria too (C1, C3) | user, a run, `hd triage` | `hd.py new` writes `changes/<slug>/change.md`; `--blocks` adds the dependency, or the member when a package is blocked | code |
| P3 | Order and slots: which changes get a run | `hd` | `facts.order`, `hd.py` list: harness, packages, then priority; a judge before code; `agents` in hd.yaml | code |
| C1 | Criteria generated from the wiki: a dialogue's ways, a shop's stock, each starting at `--at`, scope from `--paths` | `hd new`, or the dev's `hd criteria` | `hd.generated`: `stack/dialogue.py`, `stack/shop.py` | code |
| C2 | Criteria written from the sources, as the run's first act | dev run, mode `code` | `harness/brief/code.md`, the `accuracy` skill, `tracks/<track>/track.md`: all printed by `hd show` | prose |
| C3 | Criteria frozen in a form a program decides: steps a client can play, a reason on any judged row, no code on the branch yet but live's and its deps', nor before it was reset, the commits counted being named; the hook refuses an edit in the worktree before it; frozen again as often as asked until there is | `hd criteria` | `hd.py criteria`: `stack/verify.py --read`, `facts.own_code`; `hook.py pre_tool_use`; commit `<slug>: criteria` | check |
| C4 | Once there is code of its own, criteria change only by an answer; what an answer decided, never otherwise | `hd` | `facts.edited`: `hd ready`, `hd verdict`, `hd ask`, `land.py --check` and the list refuse an edit in place, a route's too; `hook.rewritten`; `criteria` refuses by `facts.own_code`, `facts.landing`, `facts.decided` | code |
| C5a | Premise, asked of the code: does live's code reference a symbol of the change's unit | `hd` | `facts.added`: the unit's `symbols` in the definition among what the repo's `added` command prints of the live commit, read once per commit; a unit only upstream main names waits for it to land (`facts.upstream`); `hd new --unit` refuses a unit the definition lacks | check |
| C5 | Premise, asked of a server, only where C5a says the unit is there: the scenarios on live, all such changes of a repo on one server, each to its first refusal | orchestrator, or the dev that froze them | `land.py <slug>... --premise`; `state/result/`; a generated change that passes is closed | replay |
| L2a | A passed scenario whose unit has official recordings: our server's packets after the option and each act that follows it beside theirs | `land.py` (in the replay) | `stack/replay.py` `beside`, `desktop.transcripts`, `stack/ab.py` | replay |
| L2d | What our server says in a scenario on a desktop, and what comes with it in the tick, as every recording that has the same words (of a talk, with the same npc) shows it | `land.py` (in the replay) | `stack/replay.py` `alike`, `ab.unlike` | replay |
| L2c | The loot tracker's scripts after the inventory of their tick, in each login of a change whose scenario reads them | `land.py` (in the replay) | `stack/replay.py` `ordered`, `ab.early` | replay |
| L2b | The client's API, measured in the app the replay brought up, kept per tree; a method that passed on live and is now a mismatch refuses | `land.py` (in the replay) | `stack/client_replay.py` `probe`: the product's `tools/api-probe.sh`, `state/probe/<tree>.tsv` | replay |
| L6 | The repo's definition measured again after a landing | `land.py` | `hd define <repo>` | code |
| D1 | A run is bound to its change, one at a time; no stack before agreed criteria | hook | `hook.py pre_tool_use` on `hd show <slug> <mode>` of a change that exists; `store.start_run` | code |
| D2 | Code on the change's branch | the same dev run | `harness/brief/code.md`, `tracks/<track>/track.md`, skills | prose |
| D2a | The change's files formatted as upstream's check wants them, with no build slot | `land.py --check` | `land.format_branch`, `land.format_merge`, `hd.yaml` `format` (`stack/ktlint.py`) | code |
| D3 | The branch merged with live, in a worktree | dev runs the command | `land.py --check`: `merge`, `worktree` | code |
| D4 | Custom ids numbered, id files merged by name | `land.py` | `ids.renumber`, `ids.union` | code |
| D5 | The repo's check | `land.py` | `land.check` runs `./check --base <live>`; cached per tree in `state/ok/` | check |
| D6 | Scope: the change's own commits, and its edits on the merge, touch only the criteria's paths; what else upstream main brings is not the change's | `land.py` | `land.scoped` | check |
| D7 | The scenarios replayed on a server and clients of their own | `land.py` | `land.verify` runs `stack/replay.py` or `stack/client_replay.py`, which run `stack/verify.py`; cached per tree and scenario set, and by `stack/replay.py` per tree and change | replay |
| D8 | Client only: the device log holds no exception; the network holds only allowed hosts | replay | `client_replay.thrown`; `stack/network.py`, when the network inputs changed | replay |
| D9 | Marked ready | dev | `hd.py ready`: mark `refs/hd/<slug>/ready` | code |
| D9a | A server change's scenarios show each case its own lines ask, or a criterion's `without` says why it does not apply | `hd ready` | `upstream.asked`, `upstream.shown`, `upstream.CASES`; a missing one comes by `hd ask --propose` | check |
| D10 | A limit met: fixed in scope; filed and the run goes on; a blocker ends it; or asked | dev or qa | `hd new` (`--blocks`, or an answer with the effect `dep`, backs a `filed` hand-back); `hd ask [--propose]`, its file played first by `land.py --check --propose`; `hd answered` | code + prose |
| J1 | Is a judge needed | `hd` | `facts.judged`, `facts.next_step`: none when every criterion has steps, paths or a `without` | code |
| J2 | Each judged criterion read once, with the checked tree's results in the brief; a dev-written scenario compared with its source | qa run, mode `judge` | `hd.checked`, `harness/brief/judge.md`; skills `qa-server`, `qa-client`, `accuracy`, `dupes`, `pr-text` | prose |
| J3 | The verdict recorded | qa | `hd.py verdict`: every judged id, a note on a failure; mark `refs/hd/<slug>/verdict/<n>` | code |
| L1 | Is landing due | `land.py`, run by the orchestrator alone | `land.due` derives `facts.next_step` before the repo's lock and inside it | code |
| L2 | Merge, ids, commit with `Change:` trailer | `land.py` | `land.land`, `land.land_together` (every passed change of the repo) | code |
| L3 | Check and replay of the landing tree; every landed change's scenarios where the merge brings commits of upstream main | `land.py` | D5 and D7 again, `land.brought`; cached when the tree is the one `--check` passed | check, replay |
| L4 | Push; refused when live moved, then again from L2 | `land.py` | `land.push` | code |
| L5 | Deploy: what runs becomes what is live | `land.py`, or the `deploy` line | `land.deploy`, hd.yaml `deploy` and `running`; the test server's restart waits for the client replays on it (`server.used`) | code |
| U1 | A package: upstream main, or the open PRs it builds on, plus the members' commits | dev run | `changes/<package>/` with `members:`; `pr-title.txt`, `pr-body.md`, `pr-comment.md`; a head without a member's commit, or, unless it is published (`facts.keeps`), the head it builds on, is no check, judge or card (`facts.lacks`) | prose, code |
| U1b | A package's own new names have numbers no one else has, and a guess its text lists is marked in its code, where it has any | dev runs the command | `hd ready`: `ids.settle` commits them on its branch, `upstream.unmarked` refuses, then the mark | code |
| U1c | A package's head built and booted alone, on upstream main and the PRs it builds on | dev after `hd ready`, or the `check` line | `land.py <package> --check`: `land.alone`, `upstream.text` on its own lines first, hd.yaml `alone` (`stack/alone.py`) | check |
| U2 | The package judged by its standing criteria | qa run | `facts.STANDING`; `pr-text` skill | prose |
| U3 | The card: every act and exact text | driver or orchestrator | `publish.card`; for a release `release_name` and the replayed APK's sha256 | code |
| U4 | Approval | the user | `hd approve <feature> <head>`; the hook refuses it to agents | code |
| U5 | Publish: push, PR, upstream's checks, one comment on a PR that was there before, at every push to it, ready; or tag, draft, files, release | `hd publish` | `publish.py`, each step logged, resumed from the first not done | code |
| U6 | A comment on our PR, a maintainer's or a review bot's, becomes a change; its ready mark names what refuses the finding next time | `hd triage`; dev | `hd.py triage`; `hd ready --next`, `refused_by` in `change.md` | code |
| U7 | A PR that others replace: one comment that lists them, then the close | `hd replaced`, then U3 to U5 | `facts.next_step`, `publish.replacement` | code |
| R0 | A new official build on Google Play archived, its port filed with its release | the `news` line, run by the orchestrator | `facts.news`; `tracks/client/official.py` | code |
| R0b | A port to an older official build than live's, which never lands: checked and its scenarios replayed on its own head | dev before `hd ready`, or the `check` line | `facts.never_lands`; `land.py <port> --check`: `land.alone` | code, check, replay |
| R1 | A release's branch at live, or at its port's head, its notes, its files built | the `check` line | `land.py <package> --check`: `land.release`, `land.notes`; `./check --release` | code, check |
| R2 | The release APK used as released, then kept with its files for the card | the same command | `stack/client_replay.py <server> --release`, on a server of its revision (`server.of_revision`); `state/stack/release-replayed` | replay |
| S1 | Is each live run moving toward its goal | orchestrator | `.claude/agents/orchestrator.md` | prose |
| S2 | Internal questions answered | orchestrator | `hd answer`; `correct` after reading the cited source | prose |
| S3 | What an agent may not do | hook | `hook.py`: approve, close, GitHub writes, a live push, another run's mobile or scratch folder, git in the harness checkout, a stack before its criteria, and in every session a search of the root or a folder above the user's own RuneLite; a hook that fails refuses the call | code (text patterns) |
| S3a | The user's own RuneLite is out of reach | both start scripts | `apart.py`: an empty folder covers it for all a session starts; `hook.py` binds no run in a session that sees it | code |
| S4 | A run's end | hook | one hand-back line, checked against the records (`hook.unrecorded`) | code |

## 2. End to end

```mermaid
flowchart TD
  P1[P1 plan a goal] --> P2[P2 file a change]
  P2 --> P3[P3 order and slots]
  P2 -->|generator flags| C1[C1 generate criteria] --> C3
  P3 --> A{agreed<br/>criteria?}
  A -->|no: the dev run starts here| C2[C2 write criteria,<br/>or C1 generate] --> C3[C3 freeze]
  A -->|yes| J0
  C3 --> J0{J1 anything<br/>judged?}
  J0 -->|no| C5a{C5a live's code<br/>holds its unit?}
  C5a -->|no| D2
  C5a -->|yes| C5{C5 premise:<br/>pass on live?}
  C5 -->|pass| X([nothing to build:<br/>closed])
  C5 -->|refused| D2
  J0 -->|yes| D2[D2 code: the same run]
  D2 --> D3[D3 merge with live] --> D4[D4 ids] --> D5{D5 check<br/>D6 scope}
  D5 -->|FAIL lines| D2
  D5 --> D7{D7 replay<br/>D8 device log, network}
  D7 -->|FAIL lines| D2
  D7 --> D9[D9 ready]
  D9 --> J1{J1 anything<br/>judged?}
  J1 -->|yes| J2[J2 judge] --> J3{J3 verdict}
  J3 -->|FAIL| D2
  J1 -->|no| L1
  J3 -->|PASS| L1{L1 landing due?}
  L1 --> L2[L2 merge, ids, commit] --> L3{L3 check, replay<br/>cached if same tree}
  L3 -->|refused: failed verdict| D2
  L3 --> L4{L4 push}
  L4 -->|live moved| L2
  L4 --> L5[L5 deploy] --> LIVE([live])
  LIVE -->|member of a feature| U1[U1 package] --> U1C{U1c its head alone} -->|passed| U2[U2 judge texts] --> U3
  U1C -->|refused: failed verdict| U1
  LIVE -->|names a release| R1[R1 notes, release files] --> R2{R2 release replay} --> U2
  R2 -->|refused: a fix is a member| P2
  R0[R0 new official build] --> P2
  U3[U3 card] --> U4{{U4 user approves}} --> U5[U5 publish]
  U5 --> M([maintainers / the release])
  M -->|U6 triage| P2
```

D10 (a limit met) leaves D2 or J2 at any point: `hd new` returns to P2 and the run goes on, unless it `--blocks`, when the change
waits; `hd ask` waits on S2 or the user in the same run. C2 to D9 are one run; J2 is a second, only where a criterion is judged.

## 3. Routines and their logged runs

Each table: the runs of one change, in order. Calls are tool calls by kind (`check`, `replay`, `land` are the harness
commands; `source` is a wiki or recording lookup; `play` is a devtools call driving a client by hand).

### A. A server dialogue (C1 → C5 → D → L; no judge)

Steps: P2, C1, C3, C5, D1–D7, D9, J1 (none), L1–L5.

| change | run | min | tokens | calls | note |
|---|---|---|---|---|---|
| Iffie (generated, no judge) | criteria | 1.8 | 158k | hd 4, shell 7, source 9 | ran the generator; 9 source lookups beside it |
| | code | 6.8 | 101k | hd 4, shell 4, source 1, check 1 | 5.7 min of it machine: check 261 s, replay 84 s |
| | **total** | **8.8 wall** | **259k** | 2 runs | landing reused check and replay (cached) |
| Valaine (generated, judged needlessly) | criteria | 1.8 | 154k | hd 3, shell 4, replay 2, source 2, land 1 | |
| | code | 6.9 | 168k | hd 5, shell 9, source 2, check 1 | |
| | judge | 1.5 | 89k | hd 3, shell 6, source 4, land 2 | nothing was judged: a stale list process (register 4) |
| | **total** | **11.6 wall** | **411k** | 3 runs | |
| Fortunato (hand-written criteria) | criteria | 4.5 | 327k | hd 2, shell 9, skill 2, source 17, replay 2 | 4 scenarios and 6 judged rows by hand |
| | code | 7.6 | 171k | hd 3, shell 7, skill 2, source 5, check 1 | |
| | judge | 2.7 | 181k | hd 3, shell 11, source 9, check 2, replay 1, land 1 | re-read the sources the criteria run read |
| | **total** | **15.7 wall** | **679k** | 3 runs | |
| Donie (premise false, then a framework bug) | criteria | 2.2 | 168k | hd 5, shell 8, skill 2, source 5 | ended in an ask: upstream already has her |
| | criteria | 7.4 | 496k | hd 4, shell 29, replay 4, skill 2, source 17 | 24 generated scenarios for what differs |
| | code | 13.7 | 481k | hd 5, shell 11, source 3, replay 2, check 1, commit 1 | a scenario found `chatPlayerNoAnim` broken; filed its fix (D10) |
| | code | 12.1 | 191k | hd 5, shell 6, skill 1, source 1, check 2 | after the fix landed |
| | judge | 12.8 | 306k | hd 4, shell 18, skill 2, source 2, check 2, land 2 | live had moved: re-check 222 s, re-replay 450 s |
| | **total** | **71.4 wall** | **1.64M** | 5 runs | machine: check 11.4 min, replay 21.3 min |

### B. A server fix with judged rows (C2 → D → J → L)

Steps: P2, C2, C3, D1–D7, D9, J1–J3, L1–L5.

| change | run | min | tokens | calls | note |
|---|---|---|---|---|---|
| `chatPlayerNoAnim` shows its line | criteria | 4.4 | 265k | hd 4, shell 10, skill 2, source 3, replay 1 | 1 scenario, 2 judged |
| | code | 7.3 | 110k | hd 3, shell 5, land 1, check 1 | |
| | judge | 6.6 | 150k | hd 3, shell 10, skill 2, check 2, source 2, land 1 | |
| | **total** | **19.7 wall** | **524k** | 3 runs | machine: check 7.8 min (2 runs), replay 3.0 min |

### C. A client change (C2 → D → J → L)

Steps: as B, with D5 the client's `./check` and D7–D8 the client replay.

| change | run | min | tokens | calls | note |
|---|---|---|---|---|---|
| Telemetry off | criteria | 3.3 | 290k | hd 4, shell 15, replay 2, land 1 | 1 replayed, 12 judged |
| | code | 43.3 | 2.24M | hd 7, shell 83, read 19, check 3, replay 2, play 25, land 1 | ~19 min network evidence by hand, 3 build-and-replay cycles, one `correct` answered in-run |
| | judge | 4.3 | 514k | hd 2, shell 22, check 1, land 1 | |
| | **total** | **52.5 wall** | **3.04M** | 3 runs | the only failure was found by replay |
| Release named by OSRS build | criteria | 1.0 | 128k | hd 5, replay 2, shell 5, land 2 | 0 replayed, 4 judged |
| | code | 6.3 | 173k | hd 4, shell 5, check 1 | |
| | judge | 1.0 | 119k | hd 5, shell 5, commit 1, land 2 | |
| | **total** | **10.0 wall** | **420k** | 3 runs | |
| `./check --release` reads the APK for keys | criteria | 3.6 | 187k | hd 4, shell 11, replay 1 | 0 replayed, 7 judged |
| | code | 14.5 | 367k | hd 4, shell 12, check 5 | 5 checks by hand: the change is to the check |
| | judge | 11.6 | 256k | hd 2, shell 15, land 4, check 3 | |
| | **total** | **30.3 wall** | **810k** | 3 runs | |

### D. A client release (members live → R1 → R2 → U2 → U3 → U4 → U5)

| change | run | min | tokens | calls | note |
|---|---|---|---|---|---|
| Release package (trial, never published) | criteria | 1.9 | 210k | hd 2, shell 13, replay 2, check 1 | |
| | code | 14.8 | 1.01M | hd 5, shell 50, commit 2, play 1, check 2 | ended in an ask: telemetry |
| | code | 1.3 | 151k | hd 6, shell 8 | filed the telemetry change, ended |
| | code | 20.9 | 947k | hd 9, shell 56, commit 1, play 23, read 3 | device run by hand; filed a document change, ended |
| | code | 3.4 | 341k | hd 3, shell 14, read 2 | ready |
| | judge | 3.6 | 400k | hd 3, shell 20, read 1, land 1, check 1 | |
| | **total** | **45.9 agent** | **3.06M** | 6 runs | card held; U4 and U5 not exercised |

R2 did not exist for these runs. Logged since, on the copy's client at its live commit, with no agent:

| step | seconds | result |
|---|---|---|
| R1 `./check --release` | about 200 | passed |
| R2 release replay: new install, sign-in, restart after a force-stop, install over itself, network (154 samples), log | 130 | passed; APK sha256 recorded |

It took six runs to get there, each a fact the hand-driven device run had been absorbing: a release is not debuggable, so its
sign-in is written as root; the server refuses the account until it logs the killed app's player out (`Logout: player=`), about
ten seconds after the session is lost; Android starts an updated app again by itself, so our start begins from a force-stop.

### E. A change to a check itself

| change | run | min | tokens | calls | note |
|---|---|---|---|---|---|
| Server check shares one Gradle start | criteria | 1.2 | 107k | hd 2, replay 2, shell 3, check 1 | 0 replayed, 6 judged |
| | code | 59.6 | 1.15M | hd 3, shell 33, land 1, commit 2, check 9 | 9 full checks by hand: each stage's broken tree, old and new |
| | judge | 2.1 | 169k | hd 3, shell 6, check 1, land 2 | |
| | **total** | **64.1 wall** | **1.43M** | 3 runs | result: check 164 s → 103 s |

### F. Landing several changes at once

Two changes adding a custom id to one file: one check (210 s), one replay (14 s), two commits, ids 63453 and 63369. No run.

### G. One run a change (C1 or C2 → C3 → C5 → D → L; no criteria run, no judge)

| change | run | min | tokens | calls | note |
|---|---|---|---|---|---|
| Herquin (criteria generated at the filing) | none | 0 | 0 | premise: replay 69 s | passed on live: nothing to build, found with no run |
| Gaius (the dev generated and froze the criteria, then built) | code | 19.3 | 562k | hd 6, check 4, replay 4, source 15 | 1 run. Machine: premise refused in 369 s, check 140 s, replay 152 s refused then 71 s passed; landing cached |
| Aemilia (filed by unit, recording 3127) | code | 7.9 | 331k | 21 turns | 1 run. Check 129 s, replay 81 s, landing cached; one question (the spawn file, outside the filed scope); 1 scenario matches the recording |
| Antonius (filed by unit, recording 1098) | code | 17.1 | 668k | hd 8, check 2, replay 4, source 6; 26 turns | 1 run. Check 253 s, replay 191 s refused then 104 s, landing cached; the spawn in scope at the filing, no question on it; one question to complete 2 of 3 scenarios (a shop opening, the options again); 3 scenarios match the recording |
| `hd measure`, 56 units in two batches (no run to file, one premise a batch) | none | 0 | 0 | premise: 557 s for 10 changes, 601 s for 43 | 25 units passed on live and closed (9 dialogues, 16 shops); the refused go to one dev run each: Aeonisig Raispher, Aleck, Amoxliatl, Artimeus, Blacksmith, Black Knight Captain and Anwen built so, none with a recording |

Gaius beside the dialogues of routine A: 562k in one run against 259k (Iffie, 2 runs), 411k (Valaine, 3) and 679k (Fortunato, 3);
his transcript holds a clue-scroll branch the others lack, and its scenario cost one `correct` question (a reading step the dev
wrote without an argument its tool requires) and a refused replay. `hd criteria` now refuses such a step at the freeze. The
premise took 369 s to be refused: each scenario waits out its 60 s dialogue timeout, and a failing one is played again on a new
server. The orchestrator was killed between the landing's push and its deploy; its successor ran the `deploy` line.

Aemilia's and Antonius's questions are each closed by a rule at the filing (C3a; register 24): Metla, filed after them, has
three scenarios with nothing for a run to add. Metla: 1 run, 11.9 min, 411k, 21 turns, no question; check 127 s, replay 158 s refused (register 25)
then 95 s, 3 scenarios match recording 1107; its landing made its dialogue and its shop true.

A batch of five filed at once (Garden supplier, Boot, Fairy chef, Dominicus, Allanna; three runs at a time) found register
26 to 31. Boot and Garden supplier closed with no code, on a premise that passed on live and matched their recordings (2 and 3
scenarios); Allanna landed with one word changed, its greeting's expression, read from the recording.

### H. The driven repos, 2026-12-26 21:51 to 2026-12-27 23:25 ET

72 runs on 30 changes, 25 of them landed.

| measure | value |
|---|---|
| runs a landed change, tokens (medians) | nothing judged (9): 1 run, 507k; a judged row (16): 2.5 runs, 1.97M |
| the harness's share | 17 of 72 runs (24%), 24% of the tokens |
| runs that ended with no record | 5, all lost when the machine stalled and their session ended |
| tool calls before a dev run's first edit (median of the runs that edit) | server 27.5, client 17.5, harness 25.5 |
| passed check, passed replay (median seconds) | server 208 and 128, client 198 and 226, harness 25 and none |
| checks that ran to a result, per tree | server 48 for 48, client 14 for 12, harness 18 for 18 |

### Not yet logged

P1 (planning a goal), U5 on a real upstream (the lab has run it), a FileStore change, a revert.

## 4. Redundancy register

Each line: what is done more than once, or by an agent where a program could; the evidence; its state.

| # | redundancy | evidence | state |
|---|---|---|---|
| 1 | A criteria run only to run a generator: C1 costs a whole run | Iffie: criteria 158k of 259k; Valaine 154k of 411k | closed: the generators run in `hd new` or `hd criteria`; no run writes criteria alone (routine G) |
| 2 | The judge reads the sources the criteria run read | Fortunato judge: 9 source calls, 181k | closed: the dev writes the criteria in the run that builds to them; a judge exists only for a `judged` row |
| 3 | The premise is found by reading, late | Donie: a 168k criteria run; Cassie and Karim: a run each | closed (C5): Herquin, filed with generated criteria, passed on live in 69 s with no run |
| 4 | A judge run with nothing judged | Valaine: 89k | closed (J1; the list is computed fresh each round) |
| 5 | Check and replay again because live moved under a ready change | Donie judge: 222 s + 450 s again; check passed 3 times | reduced (L2 lands a repo's passed changes together); open for a change that waits on a judge |
| 6 | The judge runs `land.py --check` again | every judge run logs 1–2 check or land calls; cached, but turns | closed: `hd show <slug> judge` prints the tree and its results; the judge runs no check and lands nothing |
| 7 | An agent drives the device by hand for a fixed sequence | release: 23 and 25 play calls in two runs; telemetry: 25 | closed for the release (R2) and the network (D8) |
| 8 | Rules read again inside a run | `track.md` 2–4 times a run; the client's `docs/releasing.md` up to 6; `CLAUDE.md` up to 5 | reduced: `hd show` prints the track's rules and the run's procedure once, the agent's definition holds only its never-list; open for the client repo's own documents |
| 9 | The fixed cost of a run | no run under 100k: a context of 31k before the brief, read again from the cache at every turn (9 turns: 40k written, 400k read) | reduced: one run a change where nothing is judged; **open**: fewer turns in a run, fewer tools in its context |
| 10 | A run ends when it files a follow-up, and another starts | release: 6 runs, two ended on `filed` | closed: `hd new` says go on; the hook backs a `filed` hand-back only by a change the run's own waits for |
| 11 | One step performed by two actors | two landings of one batch | closed (L1) |
| 12 | A check has no check: a change to `./check` is proven by hand | 9 and 5 full checks by hand; 59.6 and 14.5 min | **open**: the broken-tree cases as fixtures the check runs on itself |
| 13 | Client criteria are judged where the server's are replayed | telemetry 12 judged, APK keys 7, release name 4, against 0–1 replayed | **open** |
| 15 | The scripted sign-in waits without end on a screen it does not know | Chrome's first-run page: 12 min; a start whose first log lines were cleared: 18 min | closed: `mobile_login` waits only on what is seen to owe the next screen (`OWED`); any other screen, a failed read, a loaded page that shows nothing, a game that logs no state and a log without the start's first line exit 75 naming the activity in front |
| 14 | Refusals by text pattern | the hook's patterns for GitHub writes, live pushes, another run's mobile or scratch folder, git in the harness checkout | **open**: isolation in place of refusal |
| 16 | Standing judged rows on every change | accuracy, no-raw-data, playable, style, scope: 5–6 judged rows a server change, state-doc and native on a client's; one failure found by a judge in 27 changes | closed: no row is standing; `hd criteria` refuses a judged row with no reason; a package's rows are code (`facts.STANDING`) |
| 17 | A skill that says what a program already refuses | `network-qa`, read by 8 runs, beside `stack/network.py` | closed: the skill is gone |
| 18 | The check boots a server that every replay boots again | `boot` in `./check`, then the replay of the same tree; no change of routine H was refused by `boot` | **open**: `./check` skips `boot` when a replay follows (the server's `local/checks`) |
| 19 | The orchestrator spends a turn re-arming its watch | the Monitor ends after 30 minutes; an idle trial logged a turn each time | **open**: a watch that lasts the session |
| 20 | A dev run reads other changes for an example before its first criterion | Gaius: 3 minutes and 20 calls over four earlier changes' criteria, their worktrees and `stack/dialogue.py`'s source | **open**: the brief shows one worked scenario |
| 21 | A replay asks what the code can answer | Gaius: 369 s to learn there is something to build; Herquin replayed again after live moved (69 s) | closed in the sandbox: the premise is asked of the code first (C5a), of a server only for a unit live holds, once, in one batch, each change to its first refusal; not yet timed on a live trial |
| 22 | The form check passed a step its tool would refuse | Gaius: `get_inventory` with no `inventoryId`: a question and a 152 s replay | closed: `verify.py --read` refuses a step that omits a required argument |
| 23 | A check remembered as passed left no build where its replay was due | the copy: a client tree checked again in a new worktree, `no build/check/client.apk`, could not run | closed: a repo names what its check builds (`built`); a replay due where it is missing runs the check again |
| 24 | A generated scenario stops at the first thing that is not a line; a run completes it by hand | the copy: Antonius, one question and 2 of 3 scenarios completed by the dev; of 3,588 ways in 600 transcripts 1,293 end so: 790 return to other lines of the transcript (above, below, other, initial, previous, continues), 186 open something (74 a shop of the definition), the rest give or take an item or are one of a kind | closed for a shop of the definition (the shop's steps) and for a return the transcript resolves (followed); what is left is counted by kind on each unit and printed by `hd define`: of the same 600, 778 of 3,863: an interface 221, a reference only a reader resolves 238, an item 84, one of a kind 228 |
| 25 | A scenario that ends with a menu showing spoils the next: the digits of its typed `::tele` pick an option | Antonius: a refused replay of 191 s; Metla: 158 s; each dev added a walk to a tile it chose | closed: each scenario starts at a first login, where nothing is open |
| 26 | A change filed with a unit was listed before its criteria were written | Boot: the orchestrator's list saw "no criteria" and started a dev run, the premise skipped | closed: held from its first commit until its criteria are there |
| 27 | A generated scenario started nowhere | Boot, Allanna, Garden supplier: three premises refused with "NPC not found" (59–71 s each), a dev run each to add a `::tele` | closed: a unit's `at` from its recording (all 245 recorded units); none, no filing without `--at` |
| 28 | The comparison charged to an option what the player's walk away caused | Dominicus and Allanna refused for a change of music area and the stat HUD's timers; a hold and a second run for Dominicus | closed: a walk ends the window, a click walked away from is no sighting |
| 29 | The wiki's own notes and titles in expected text | Garden supplier: `{{sic|…}}` in an option, 'Thorny hedge (bagged)' in the stock: two questions | closed: the note stripped; an item named by its page's infobox |
| 30 | A section that no Talk-to starts, a random pick, a condition's cases and a monster's lines were generated as Talk-to ways | Fairy chef: two of three scenarios, one question; the first `hd measure`: 11 of 12 refused, 4 closed as no scenario at all | closed for the count and for what a program can write: `state`, `random`, `cases`, `untalked` counted; a random pick and one-line cases are one step expecting any of them; a heading that is another option opens its section. **open**: 'Using <item> on' (301 sections) |
| 31 | `use_item` finds no 'Use' among an item's options on this client | Fairy chef: a question, a menu workaround, an unsteady replay (226 s) | closed on the copy: `client-devtools-use-item` landed after one run and three replays; the real client repo takes it at the cutover |
| 32 | A symbol merely mentioned in live's code was taken for a handler of its option | the first `hd measure`: 11 of 12 premises refused | closed: `stack/code.py` prints `<symbol>:op<n>` for a registered handler; only that is `measure` |
| 33 | A test account's name was a hash's letters, and Central refuses a name that spells a listed word | Anwen: a run ended on a 401 at every sign-in | closed: the name is digits |
| 34 | The scripted sign-in waits without end on a game that hangs in a state it knows | a start at 'Loaded world map' (raw 5): 26 min, its cycles going on | closed: the game's cycles are counted while nothing it logs or draws of its loading moves; the same hang made again ended in 166 s, exit 75 (`HUNG`) |

## 5. Where the cost is

| layer | failures found: trials (18) | driven repos (36) | share of tokens: trials | driven repos |
|---|---|---|---|---|
| check | 0 | 18 | machine time only | machine time only |
| replay | 17 | 6 | machine time only | machine time only |
| prose: criteria runs | — | — | 20–26% | none: the dev's run writes them |
| prose: code runs | — | — | 53–60% | 85% |
| prose: judge runs | 1 | 12 | 18–19% | 15% |

A failure is a refused line of a change's own check or replay, or a failed row of a judge (`harness/kpi.py`); a batch's landing is not counted.

Machine time per change: server check 103 s after routine E's change (164–280 s before), server replay 80–110 s (7 min for
24 scenarios), client check 175–210 s, client replay about 85–110 s and about 65 s more for the probe (171 s on the copy: 1,175 of 1,252
methods pass, every one shown by that run).
