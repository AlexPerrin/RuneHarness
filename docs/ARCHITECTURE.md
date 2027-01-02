# Architecture

The one solution built to docs/REQUIREMENTS.md. What happened is stored as commits and refs in the repo it happened to; `hd`
derives each change's next step from those and changes nothing; `land.py` moves live branches and `hd publish` carries
out a card the user approved.

## The parts

```
harness/facts.py    a change's folder, the marks, what is live, next_step(); hd.yaml
harness/hd.py       the list and the commands that write one record each
harness/land.py     the only way onto a live branch
harness/room.py     the one order of all that waits, the build slots, the disk's room, who uses an image, the end of what a build leaves, the recovery from a stall
harness/ids.py      custom ids on a server merge
harness/upstream.py what upstream's AGENTS.md and its reviews refuse of a change with a feature
harness/publish.py  the card, the approval, the publish; reads of GitHub
harness/store.py    the five tables, live runs
harness/hook.py     binds a run to its agent, denials, the hand-back line, the context limit
harness/apart.py    runs a session where the user's own RuneLite is an empty folder
harness/brief/      a run's procedure by mode (code, judge), printed by `hd show` after the track's rules
harness/kpi.py      each run's minutes, tokens and validation calls; each change's failures by the layer that found them
stack/verify.py     replays scenarios on running clients
stack/server.py     a test server of one checked tree
stack/sweep.py     removes what outlived its process, session or run, the images and clientscripts of trees nothing names, and the worktrees and branches of landed and closed changes
stack/desktop.py    its desktops: RuneLite through RSProx on Windows
stack/dialogue.py   a dialogue's criteria from its wiki transcript: a scenario for each way through, each line an expect
stack/network.py    what the app asked the network for during a client replay
stack/mobile.py     its mobiles: our APK on an Android emulator on Windows
stack/memory.py     when a desktop or a mobile may start, and a replay its server: Windows' free memory, promised to one after another
stack/wsl.py        what WSL holds of files, given back to Windows
tracks/client/official.py  the official build Google Play serves: archived, its port filed
stack/windows.py    Windows' programs, launched from WSL: none that never returns is waited for alone
stack/library.py    Central's and FileStore's own build: check, publish; the RSProt a server's tree names
stack/ktlint.py     the Kotlin of a commit as upstream's formatter writes it, without Gradle
stack/alone.py      a server package's head under live's check and upstream's gameval jobs
stack/client_replay.py  a client tree's APK on a mobile of its own, on the test server that runs
check               this repo's own checks
changes/<slug>/     change.md  criteria.json  ask.yaml  pr-title.txt  pr-body.md  pr-comment.md  pr-reply-<id>.md  handoff.md
hd.yaml             the repos, `drives`, the clients, agents, hold, free, disk, holds, builds, context_limit
state/              hd.db  ok/<repo>/<tree>  built/<repo>/<tree>/  clientscripts/<tree>/  steps.jsonl  play.json  accounts.secret  unanswered/  gh/  scratch/<slug>-<run>/  *.lock   (git-ignored; all but hd.db can be deleted)
```

In a product repo: `./check` (the client's stages: lint, build, privacy, apk); on the server's staging alone, the pin `local/checks` (`./check`, `api/checks`) and
`stack.lock`, which names the Central and FileStore commits the server is built with.

`drives` names the repos this harness may push, deploy and publish. A repo is driven by one harness, so another version
can run beside it; `hd` lists nothing for the rest, and `land.py --check` still works on them. RSProt's fork (`~/src/rsprot`), which the
server's build takes its protocol from, is not among the repos: it has no check of ours. The server's `check` first runs `stack/library.py rsprot`, which
publishes the version the tree names from the commit of its tag `android-<version>`, once, to the folder `./check` reads. A version with no such tag refuses the change.

A trial runs on private copies, `~/src/openrune-copy` and `~/src/client-copy` (bare folders as remotes, a `hd.yaml` of their own). The
copy's card `pr-release-243.3-v0.1.3-client` is a trial and is never published.

## Where each fact lives

| fact | stored as | written by |
|---|---|---|
| what is wanted | `change.md`: front matter `track priority deps feature goal hold closed units refused_by replaced`, title, body | the user, a plan run, `hd new` |
| what done means | `criteria.json`: `{id, text, source, on?, steps?, paths?}`: `steps` are replayed, `paths` are all the landing lets the change's own commits and edits on the merge touch, a criterion with neither says why in `judged`. Agreed as the last commit `<slug>: criteria` of this checkout, or an answer after it, holds them; a package's are standing (`facts.STANDING`) | `hd criteria`, before the code: the generators at filing, or the dev's own run |
| a question, its answer | `ask.yaml`: `{text, options: [{id, text, effect?}], recommend?, propose?, answer?, words?}`; effects `dep` (into `deps`; a package, which has no `change.md`, waits by the answer itself), `waive`, `add`, `correct` (the criteria in `propose` replace their ids), `accept-difference`, `close`, one the answer could not carry out on that change refused by `hd ask`; the asking run waits in `hd answered` unless the question is the user's | `hd ask`, `hd answer` |
| the code | the branch `<prefix>/<slug>`; a package's is its feature | dev |
| the dev says it is done | `refs/hd/<slug>/ready` | `hd ready` |
| the judgment | `refs/hd/<slug>/verdict/<n>` | `hd verdict`; `land.py` when it refuses |
| it is live | a commit on the live branch's first-parent line with the trailer `Change: <slug>`, no later `Reverts-Change:` | `land.py` |
| what runs | the commit the repo's `running` command prints, and after it what else a deploy would change | its `deploy` command |
| runs, cards, approvals, publish steps, triage | `run card approval publish_step finding` | the hook, `publish.py` |

A change's folder is committed to this checkout, alone, by each `hd` command that writes it and at each run's hand-back; these
commits stay local.

A mark is an annotated tag object under `refs/hd/`, its message JSON; a plain, `--all` or `--tags` push does not send it.
What only reads (`hd`'s list, `hd show`, `hd card`, `hd approve`) reads a repo's branch heads and marks once (`facts.one_read`), so a line's step and the head it
names are of one moment, whatever a run commits meanwhile.
A ready mark names the one it replaces, so marking the same commit again is a new mark. A verdict names the ready mark and
the digest of `criteria.json` it judged and counts only while both are current. A change with no judged criterion (each has
`steps`, `paths` or a `without`) needs none: its ready mark lands on its check and its scenarios.

```mermaid
flowchart TD
  A{closed, or landed?} -->|yes| D([done, and an open ask of a landed one is listed])
  A -->|no| W{an open ask, else held, else a dep not live?} -->|yes| X([wait, for the first of them])
  W -->|no| C{agreed criteria?} -->|no| Q1[dev: criteria, then code]
  C -->|yes| R{ready mark at the tip?} -->|no| V1[dev]
  R -->|yes| M{a package whose head lacks a member's commit, or, unless it is published, the head it builds on, or whose own number upstream main took?} -->|yes| V1
  M -->|no| P{a PR's package or a port to an older build whose head has not passed alone, or a release not made, built and played?} -->|yes| K0[land.py --check]
  K0 -->|refused| V1
  P -->|no| N{a judged criterion?} -->|no| L0[land.py]
  N -->|yes| J{a current verdict?} -->|no| Q2[qa judge]
  J -->|FAIL| V1
  J -->|PASS| L{a package?} -->|no| LAND[land.py, or done for a port to an older build]
  L -->|yes| CARD[card]
```

A dependency is met once it landed; for a change off the server, once the test server runs it; one that never lands, once its release has passed its judge. A library's change is live
once staging's `stack.lock` holds it. A package is derived: the changes of one `feature:` on one repo, in dependency
order; it waits for its members to land, and code it lacks is a new member (`hd new --blocks <package>` gives it the feature).
A head that lacks a commit a landed member brought to live is its dev's, and `hd ready` refuses it (`facts.unpicked`): the head holds a commit when
its history has the pick (same author, author date and subject, no commit's time compared with another's) or applying the commit is clean and changes nothing, to the head or to the upstream main it stands on (their merge base), which may hold it by a squash.
Amending keeps that name, so `hd ready` refuses a member's commit whose name is on another patch in its package's head (`facts.amended`): dated anew, it is one the package lacks. A replaced feature's package waits for the first PRs that take its place (Publish), and has no dev or qa run.

A package builds on each other feature a member of it depends on a change of (`facts.bases`), and waits (`facts.unopened`) until that feature's PR is open at its package's head, with
the changes its members need in it, or merged, the commit GitHub names as its merge or its squash being in the clone's upstream `main`. For one in
its own repo the branch starts at that head, or holds that merge (`facts.beneath`): `hd show` prints where it starts and what to `git merge`. A
head without it lacks it as it would a member's commit, so a base that merged is a dev run, and an open PR gets an update card. A base that only moved
is one for a head that is not published, or that needs a run anyway; a published head that lacks nothing else stays as it is (`facts.keeps`), listed as
waiting for the base's merge, since the squash makes it take upstream `main` after that whatever it took before. It does not stay where it conflicts with upstream
`main`, where `main` gave its number to another name, or where a check at it is red. As a base's PR
is at its package's head whenever a card is drawn and no PR is ever force-pushed, GitHub shows every commit of it there first. What is its own is told from one
commit (`facts.told_from`): what the head holds of upstream `main` and of those PRs, merged by git where that is several. The check and the card's count of commits and files read only the rest. GitHub must be able to show the rest too (`facts.apart`), or the head
lacks it: while a PR it builds on is open, from one commit of its history that holds all it builds on and nothing of its own (`facts.joint`); once all are
merged, as its whole diff, where a file no commit of its own changes is one the squash left out and the merge kept. Once its own PR is merged it takes nothing more.

## Check

`./check --base <live>` in the merged tree, or the command `hd.yaml` names. Exit 0: passed. Exit 1: the change fails, one
line each, `FAIL <stage>/<rule> <what> -> <fix>`. Anything else, 75 by convention: could not run, which says nothing
about the change; so does exit 1 without a FAIL line. A pass is an empty file `state/ok/<repo>/<tree>`; the checks are in
the tree, so the tree is the whole key. Each check and replay the landing runs, or finds already passed, is a line of
`state/steps.jsonl` (the change, the tree, the seconds, the rules that refused), which `harness/kpi.py` reads.
This repo's tests write under no harness's `state/` and wait in no queue of the machine's: `tests/__init__.py` gives each test process, and what it starts, folders of its own as
`HD_STATE` and `HD_SLOTS`, and `harness/` and `stack/` name them by `store.STATE` and `room.slots` alone, which `tests/test_state.py` holds.

The server's stages, cheapest first, each run only when the one before it passed (`local/checks`):

| stage | refuses |
|---|---|
| lint | RSProt of another revision than the game's; a comment or a module dependency upstream rejects, on the change's own lines (not live's, not the merged upstream main's); upstream's formatting |
| cache | a cache or gamevals that do not pack |
| symbols | a symbol the code names that has an id and no definition in the built cache; `api/checks/undefined.txt` holds those known |
| build | what does not compile |
| test | a failed test of a module the change touches. One that also fails on live or on the merged upstream main is named and refuses nothing |
| boot | a server that does not reach "Server ready", in a network of its own |

A PR's package is checked on its head as it is, on upstream main and the PRs it builds on, with nothing of live in it: `land.py <package> --check` runs the repo's `alone`
command there (else its check) in a build slot, its pass `state/ok/<repo>/<tree>-alone`. `hd` lists it as `check` until that head passed,
before the judge and so before the card, and `hd show` prints the result: the PR's box on the build and the boot is ticked from it. A
refusal of the marked head is its failed verdict. The server's is `stack/alone.py`: upstream's tree holds no `./check`, so live's
(`check` and `api/checks`) is laid over it and compares with what the head builds on; around it run upstream's own gameval
jobs, with its snapshot of the revision: `fix_gameval_conflicts.py --check` before anything is built, `checkGamevals -PfailOnMissing` last.

## Land

```mermaid
flowchart LR
  F[fetch live] --> M[merge in a detached worktree] --> I[custom ids] --> K[commit with the trailer] --> C[check the tree] --> V[replay the scenarios] --> P{push}
  P -->|live moved| F
  P -->|accepted: it is live| D[deploy]
```

- What waits on this machine goes in one order (`facts.turn`, given on as `HD_PLACE`): the change's best tier as `hd` sorts, a landing before a check, a change something open waits for
  before one nothing does, then the `land.py` that began first. Each wait, for a build slot, a landing's or a check's lock, or a client's memory, is a file in `~/.cache/hd/queue` named after what it
  waits for, that place and its process, void once that has ended (`room.queue`); only the first takes what is free. What holds a lock stands where the best stands that waits for it, so the
  build of a P3 landing goes before a P2 check while a P1 landing waits behind it.
- One landing per repo at a time, one `--check` per change (flock, freed with the process); a check holds one of the machine's
  `builds` slots, and runs in a systemd scope named after its process, killed whole when it ends. A build whose process is gone is killed before the next takes its slot, so two never overlap; one that runs while the whole machine stalls for memory (`/proc/pressure/memory`) is killed and exits 75 (`harness/room.py`). Each build's Kotlin daemons write their ports in a folder of its own, named after its scope and removed with it (`GRADLE_OPTS`, `kotlin.daemon.options`): a killed daemon leaves its file, and under WSL a connect to a port nothing listens on hangs. The push is the commit point: git refuses it when live
  moved, and the landing goes round again.
- Formatting takes no build slot. Before the merge `--check` runs the repo's `format` on the files of the change alone, and what it changes is a commit on the
  branch, brought into its dev's worktree by a fast-forward (uncommitted work in its way: `land/uncommitted`). A file of the change that the merge holds
  otherwise than the branch is formatted in the merge, at the landing too, so both make the same tree. The server's is `stack/ktlint.py`: the ktlint version live's build files name, run on live's
  `.editorconfig` in one JVM of 512 MB, its jar downloaded once a version from Maven Central to `~/.cache/openrune-check/ktlint/`. A package's head is not touched: its commits are its members', formatted by then.
- No build starts while the disk that holds them (hd.yaml's `disk`: C:, where the virtual disks of WSL and Docker are files) has
  less than `free` GB or is not mounted: exit 75, from every command that builds, as all take their slot from `room.build`. What is built
  still runs and lands. `hd` then has one `disk` line, with each virtual disk's size (`holds`) and what is free inside it, which a
  build can fill without the disk losing any; the files themselves shrink only by a compaction, the user's.
- Before it reads that room, each build removes the entries of Gradle's build cache (`~/.gradle/caches/build-cache-1`) that no build has read for two days
  (`room.unused`; Gradle's own cleanup waits seven). The fact is the file's read time, which a cache hit moves and the kernel writes at most once a day, so an entry goes
  at three days by it. It holds every slot meanwhile and passes when another build has one: Gradle fails a build whose entry goes between its lookup and its read.
- A command is not run again on a tree it passed (`state/ok/<repo>/<tree>`). A server's replay keeps each change's pass too, by the tree and
  its scenarios, and plays the rest alone ("Verify"). The files a repo's `built` names, which its
  check leaves in the worktree (the client's APK), are kept by tree in `state/built/<repo>/<tree>/` for the replay and the deploy; a
  tree whose build is gone is checked again when either needs it. A client's deploy puts them in `state/client/`, which every
  server's mobiles and desktops start from.
- A refusal is a failed verdict carrying its lines. A host's fault records nothing.
- Killed before the push: run it again. After it: `hd` lists `deploy` until what runs is live.
- A conflict is resolved in the worktree of `land.py --check`, never by merging live into the branch. What a dev
  commits there, a resolution or an edit of a file git merged by itself, is the change's edits of the merge: `refs/land/<slug>` in its repo, a
  commit of the merge as the dev left it on the one git made. The next check and the landing put that difference on their own merge, three ways, and
  name its files; a file in conflict is resolved once an edit answers it and no marker is left. A later commit in the worktree corrects it (`git
  update-ref -d refs/land/<slug>` starts afresh), `hd show` prints how to read it, and a conflict typed there and not committed is refused
  as `land/uncommitted`, the worktree kept, until `git checkout -f` there drops it. For a `--from` the name is `ref-<ref>`.
- A library (`locked_in`: Central, FileStore) lands with the server built with it. Its merge passes its own check
  (`stack/library.py check`) and is left where the server's check reads libraries (`publish`); then the server's live with that
  commit in `stack.lock` is checked and plays the scenarios. Both pass, then the library is pushed and right after it the server;
  either refusing leaves both as they were. Killed between the two pushes, no lock names it, so it is not live and lands again. The
  merge commit is dated as the live it stands on, so a `--check` and the landing make the same commit and nothing is checked twice.
- Upstream main's commits reach live only with every landed change's scenarios replayed. A change's branch starts at the commit of it that live
  holds (`facts.start`, printed by `hd show`), so its landing brings none; a merge that does bring one, whatever branch it came by, replays them all beside
  its own, at `--check` too (`land.brought`). A package's branch starts at upstream main itself, or at the PR it builds on.
- `--from <ref>`: a moved pin or upstream main, with every landed change's scenarios in place of a verdict. `--revert`: a
  closed change leaves. `--deploy`: what runs becomes live.
- **Upstream's rules** (a repo with `gamevals`, a change with a `feature`; `harness/upstream.py`): on the lines the branch adds to
  what it holds of upstream main and of live (what it builds on has landed), `upstream/<rule> <file>:<line>` refuses what AGENTS.md and its reviews do. Before the merge, from the text:
  `gameval-built`, `reverse-mapping`, `unnumbered`, a name still `-1` that live has numbered, `quirk`, a line added to `docs/quirks.md`,
  `comment-in-data`, any comment in a TOML of `.data/raw-cache` or an `npcs.toml`, `param-number`, a number under `[npc.params]` for a param whose Kotlin type is a gameval table, `pack-unread`,
  a pack without a `PluginPack` (the cache build finds packs by that class: it, the check and the boot pass without what is in one that has none), `doc-in-module`, a new `.md` under `content/`, `lazy`, any `by lazy` in Kotlin of `src/main` or of a test (no other rule reads a test), and in Kotlin of `src/main` `own-roll`, a whole-number roll taken against a running sum of weights in a file that gives items, and `data-in-kotlin`, a `mapOf` of
  gamevals to constants outside a pack, `enum-number`, an enum of the cache by its number, `shop-rates`, `shops.open` given constants where the npc's params have the rates (the price of a sale in a dialogue
  is no shop's: no param holds it), `every-type`, a pass over all npc or loc types, `silent-lookup`, a `startup()` that returns where a definition is missing, or any function that does where `ServerCacheManager` lacks one the code names by a literal or a constant, `diary`, a diary's own varbit written or its counts read
  (a reward may ask whether one is complete), and `constant-case`. A list, a `when` or an enum of gamevals may be the allowed form, as may a varbit set at login, a loc changed beside a door's name and
  a lookup in play that goes on without what it lacks, so those are the judge's (`reviewed`, `harness/brief/judge.md`).
  A package's head is read the same way before its check, on its own lines, so what landed before a rule was written is met there; and `hd ready` refuses one whose
  `pr-body.md` lists guesses while it adds code outside `.data/raw-cache`, `npcs.toml` and the names' files and no line of that says `UNVERIFIED:`. After the check, from the classes it
  compiled: `held-entity`, a field of an object, an injected class, a script or a file that keeps a Player or an Npc, itself, in a
  collection or in a class of the files the change adds lines to and the merge has. It is in the harness and not in `local/checks` because a tree does not say
  whether its change goes upstream. A landing's worktree is made afresh, so a cached pass has no classes: `state/ok/fork/<tree>-held-<tip>`
  says they were read, and without it the check runs again. What it cannot see is in `tracks/fork/track.md`.
- **Custom ids** (a repo with `gamevals`): a dev writes a new name with `-1` and the merge numbers it. Of two names with one
  id, upstream main's keeps it, else the live one. What upstream main numbers is read at its newest commit that the merge holds
  (`ids.held_of_main`), never at its tip, so the same merge is the same tree; what its later commits number is settled when they are merged. Each id given is from the middle half of what the cache leaves free in its
  table (`ids.place`): above `max-ids.toml`'s, at most 65534, an area's at most 32766 (the engine's limit). Upstream's own tool, and so everyone there, counts down from the
  top, a quarter of the table away, and the cache grows from below into another quarter. The name alone gives the row its number is the first free one of, so a name has
  one number on live and in every package wherever that is free. A `gamevals.toml` or `.rscm` both sides changed is merged by name
  within each section, so it never conflicts and a name is one line: where both changed it, live's, whose number is in use. A number
  upstream main gave is upstream's only while the name has it. A name of ours that main merged from
  our PR with another number keeps live's, and takes main's when it has to move. Saves key ids by name. A package never meets that merge, and its
  numbers need not be live's: `hd ready` numbers what it adds itself, and commits that on its branch (`ids.settle`) before it marks it. A number stays while no other name has it in upstream main,
  in what the package builds on or in an open PR of upstream (one that cannot be read is named), and upstream's tool leaves it alone. What it builds on is numbered by the package that
  adds it. A package whose own number main has since given to another name is a `run` in `hd`'s list, which names the numbers
  (`facts.lost`): its PR's own check says so only when it runs again. The new head is a card like any other.

## Stack

`stack/server.py image` packs `server:<tree>` from the checkout `./check` built, as upstream's release bundle; nothing is
built twice. Beside it, `osrs-mcp:<tree>` is that image with the tree's own osrs-mcp, which the check's build also made
(`stack/Dockerfile.osrs-mcp`), and `state/clientscripts/<tree>/` is every clientscript the check's packer compiled, decompiled: the
stock ones less those our packs replace, and the packs' own. `up <name> <tree>` runs it as `server-of-<name>` on free ports of 127.0.0.1, with its own key pair, database
and sign-in; the container's labels are the only record. It refuses a client config that names another host. `down` stops
it and removes its database; `resume` starts the same tree on the same database. Its files are copied into the container and
its database is a docker volume: Docker Desktop's bind mounts do not outlive a WSL restart.

A test server's `hd.owner` label is the process it is for: the replay, or the session that ran `up`. `stack/sweep.py` removes a server whose owner is gone or whose change's run has ended (the hook
holds a run to servers named after its change), with its clients and database, stops a mobile whose own `owner` or launcher is gone or whose run has ended, on a server that stays too, removes a desktop by its own `owner` in the same way, whatever became of its server, and ends the builds and lookups whose process is gone. The scratch folder of an ended run goes too. Should
the machine stall with no build to end, the newest test server goes.

Nothing sweeps by the clock; `store.sweep` starts one, detached, on what makes something unowned, its lines in `state/sweep.log`:
- a run's end, recorded only by `store.end_run`: hand-back, loss, `hd stop`; and a change's close;
- the end, a kill included, of a process that owns a server, a mobile or a desktop, or that holds something (`room.hold`: a landing, a replay, an
  `up`). One sweep for each such process waits on its pidfd, and then runs the harness's code as it is by then;
- the start of `hd --follow`, for what ended while no sweep waited: after a restart of the machine, or a waiting sweep that was killed.

A mobile whose launcher alone died and a lookup whose keeper was killed go with the next of these; a start of a mobile ends the first itself.
A stall has no owner whose end could be waited for: `hd --follow` reads the kernel's count of the last minute once a minute, and sweeps only when it says so.
Sweeps run one at a time. A server, with its desktops, or a mobile that a process holds is being made or played on, so it is passed over and looked at when
that process ends; one not held is asked again who owns it, under the lock, before it goes.

A sweep also removes `server:<tree>`, `osrs-mcp:<tree>` and `state/clientscripts/<tree>/` of each tree that nothing names: no container, running or stopped; not live's
tree; not that of a branch `revision/<n>`; not the last tree `land.py --check` made of a change that is open or has a live run (`state/steps.jsonl`). It removes
nothing when one of those cannot be read. A process holds the trees it uses until it ends (`room.hold`: a landing from its check to its
deploy, `stack/server.py` before it looks for an image), and the sweep passes over a tree that is held; one it is removing is waited for, found gone, and
packed again from its checkout, which is built first where nothing of it is left. Docker's build cache is Docker's own to collect: its rule keeps
about 20 GiB beside what images share (`docker buildx inspect`).

It removes too what earlier versions of the harness left in Docker, by the names they gave it (`LEFT` in `stack/sweep.py`), and an image of a server or of its
lookups that has no name any more. Docker holds other projects' things too, so no other image or volume is looked at, whatever its age, and what a container has, running or
stopped, stays.

Last, in the repos this harness drives, a sweep removes the worktrees of each landed or closed change that has no live run. A dev's, `<repo>/.worktrees/<slug>`,
stays while it has an uncommitted file, evidence, or a commit no remote-tracking ref holds, and each sweep names it in a `kept` line. One `land.py` made is
locked by git with the reason `land.py: <what it is made of>`, written as it is made: its changes, or `<repo>:<commit>` for a ref or a deploy. A refusal or
a kill leaves it there for its logs and its conflict; once each of those is landed or closed (a commit: on live) it goes with all it holds, and `refs/land/<slug>` with it. One `land.py` is using is held and passed over. The change's local branch goes too once no worktree has it checked out and a remote holds its
tip, unless the change is a feature's member, whose package is made from it. A worktree or branch no change names is a person's, and is not looked at.

The lookups (`gameval_search`, `cache_search`) answer from what the live server runs: `mcp/osrs-mcp.sh` starts `osrs-mcp:<tree>`
of the tree on that server's container, so jars, gamevals and cache are of its revision. `mcp/serve.py` asks for that tree
(servers.json's `osrs-mcp source`) before each request and starts the session's server again when a deploy has moved it.
The image is offline (`OSRS_MCP_OFFLINE=1`): a start downloads neither the dumps nor rsprox.com's index, so its `dump_*` tools have no
data. The wiki is asked live; recordings are read from hd.yaml's `recordings`.

What differs from upstream's example `game.yml`, and why: `central.http-port` 9090 (the example leaves Central's http on
another port than upstream's own test server), no idle logout (a run's client idles while its agent reads), quests
`respect-progress` (the example skips every quest check), the sign-in's secret. The realm runs at live's rates, with world
256 beside 255, every new character a member.

`stack/desktop.py start <name>` adds a desktop: signed in through that server's Central as an account of its own, an administrator's never an ordinary one's, logged in with
Play alone, its `port` printed: `<devtools port>-<key>`, which names it in every call, its devtools endpoint answering that key alone
(stack/DevtoolsOwner.java). The key is made at the start and only printed, so a script with the port of a desktop that is gone is
refused by the one that has the port now, whatever it reads there. A desktop is one directory, `DESKTOP_DIR/run/<N>`, claimed by its mkdir and holding all
that is known of it: `owner`, `guard` (the digest of its key), `launch.log`, its home. `owner` names its server and the process it is for, by pid and start tick: its
server's, or on a deployed server the session that starts it, with the change of `as <change>`, which the hook asks of a run there, and the process of `for <pid>`, by which a script
says that its desktop goes with it too: a script that is killed can stop nothing itself, and its session may live for days. With no process recorded (a person's) it
goes once its server is gone; an `owner` that cannot be read stops what asked, never passes for no desktop. `stop` ends the JVMs
carrying that desktop's marker and no other, those of `as <change>` alone when it is given, then removes the directory. It opens no URL (stack/DevtoolsOwner.java), its
launcher takes a local target only, and one found connected to an address of a Jagex host is stopped.

A client's account, a desktop's and a mobile's alike, has its name and its password from `state/accounts.secret`
(`server.account`, `server.password`: an HMAC each), which the first start makes, readable by its owner alone. No log, command line or
environment holds it or a password: this repo and the accounts' names are public, and tell none. Another secret gives other names, so it may be deleted.
`server.administrator` makes an account an administrator,
at each start and each `again` that asks for one.

`stack/mobile.py start <name>` resumes the server's one mobile from a prepared phone, read-only, so nothing of a run stays on
it: Agent_Lite booted once by the installed emulator and saved, named after that emulator's version, and made again when it changes. Its only resolver and way out are stack/allow.py (two RuneLite hosts); before the APK is installed, every other host is seen
not to resolve and no public address to connect. The APK (`state/client/`) must carry the server's key pair, `state/key`, and be
of its revision. The app's package is read from the APK as it is installed and kept in the phone's directory, where `again`, the sign-in and the replay ask for it: nothing here names it. The sign-in (`stack/mobile_login.py`) waits only while the system, the app, Chrome or the
server is seen to owe the next screen (its `OWED`, each with the fact that ends the wait). A wait on the game counts the game's own
cycles through its devtools: 3,000 of them, twice the silence after which the client itself drops an update connection, with no
new state, page or loading text is a game that hangs, exit 75. Any other screen it has no act for, one that could not be
read or did not take its one tap or text among them, is read once more and then ends the start with exit 75 and the activity in front, as a screen it
cannot name does at once, with its picture, its windows and the input they were given, and its log kept as
`failed.png`, `failed.windows` and `failed.logcat` in the phone's directory. What takes a tap in Chrome is read before it: a window attached to the tab
that lies over the field or button is such a screen, and Chrome starts with its help bubbles, which are such windows, off. `stop` ends the emulator while it still holds its port, and its DNS relay. What an
emulator writes, gigabytes, is in a directory of its own named after its port (`hd-temp/<port>` beside the AVDs), as one that is killed
deletes none of it: it goes at the `stop`, and before the next start on that port.

A desktop or a phone starts once Windows has free what that kind takes (2 GB, 2.9 GB) and 1 GB more, besides what others were promised and have not taken (`stack/memory.py`).
A start's promise is a file beside the queue of all that waits (`room.queue`, Land), whose order it takes: it counts until the client is logged in, so has its memory, or its process has ended.
A replay is promised its client's memory before it brings its server up, and until that server goes; where the server itself took it from Windows, it goes, and the replay waits for that too, 2 GB at most.
It has one client at a time, as a scenario plays on one: the next has the memory of the one before, so no replay holds one client and waits for another. The API probe alone plays two, a desktop
whose login the app is to see: a client's replay that has one is promised both before its phone starts (`also`, 5.9 GB free), and the desktop's stay promised while the scenarios play. What is not the harness's may take
them meanwhile: `memory.fits` asks before the probe, and where they are gone so is the phone, and the probe alone is played on another once both fit again. That desktop itself never waits, as its phone is up. One that waits says what for on its
check's output, and how much Windows has. No wait has a time limit, and nothing counts the clients.
Windows is asked what is free with no lock held (`memory.lock` covers files alone), and the answer decides only while no promise was made, changed or left since it was asked: one from before a client
took its memory, whose promise is gone, would give that memory twice.
Windows counts as used what WSL holds as file cache, and gets back only what is free in pieces of 128 KB or more (`page_reporting_order`). So the first of the queue, where memory is what it lacks, has WSL give first (`stack/wsl.py`), in two
steps, as neither does it alone: the user's cgroup lets go of as many files as are missing (`memory.reclaim` with `swappiness=0`: nothing is swapped; 2 GB of files stay for the builds), which leaves scattered pages, and
taking memory in 2 MB pages, let go at once, has the kernel join them. Of 1.5 GB dropped Windows had 0.4 after the first and 1.1 after both. Pages are held only while 1 GB of WSL is free, and not at all where Windows, which
lends what was whole already, would have less than 1 GB. It is asked again once Windows' free memory rises no more, or, after it gave nothing, once it holds 1 GB more of files.

A launch into Windows may never return, whether its program runs there or not. All go through `stack/windows.py`. A question, or what may run twice (`netstat`, `jps`, `tasklist`, `taskkill`, the free memory), is
launched again beside those that have not answered, after 1 s, 2, 4 and so on, and the first answer is taken. What does a work that may not run twice (`robocopy`, `javac`, `keytool`, RSProx's decoder, `adb`) is lost
once two looks at Windows' processes, 150 s apart, show none of it, or the same ones that read and wrote nothing and took under a hundredth of a processor: exit 75. A desktop, an emulator or a DNS relay that is
being started is lost once two looks show none of it. The launcher of what is lost or no longer needed is killed, and Windows ends the program with it.
Where every client that is up is of a run that itself waits here, a `--check`'s own run among them, neither a build nor a replay that was promised its client runs, and WSL has no more files to give, no wait would end: the last of those runs in the
queue exits 75 and names its clients, whose end gives the others their memory.

What may be held by one that waits for a client:

- the build slot, never: a client asked for from inside a build's scope is refused at once (`memory.granted`, by the kernel's word on the process, `room.building`), whatever is free. A check that needs
  a client has it in its replay, which begins once the slot is free; a repo's tests start none.
- a client, never: a replay has its server and its clients only within its promise.
- a server of its own, yes, as a run's whose desktop is asked for after it, or a client's replay of another revision: that start goes before all that hold none, which wait for what it holds.
- its change's `--check` lock or its repo's landing lock, yes: its holder then stands where the best stands that waits for that lock.

One phone runs at a time on this machine: a start waits, by the same queue, until none is up or promised, naming the one it waits for, and meanwhile holds off no desktop. Of those that wait for it
the one with the fewest scenarios to play on it goes first (`memory.turns`; a start by hand counts as one), equal ones in the queue's order, and it stands where the best of them stands, as they all wait for it.
Between two scenarios a server's replay asks whether the first of the queue waits for what it holds, the phone or Windows' memory, with fewer scenarios to play than it has left (`memory.shorter`). If so its client and its
server go, and it waits in the queue to play the rest on a new server: each scenario starts at a first login, so none is played twice for it, and what RSProx recorded is decoded first, to be compared once all is played. It stays where its client's
memory and what its server was seen to take of Windows' would not be enough for that one, and for one of its own run or on its own server. While the one it gave way to waits, it stands no better than right behind it (`room.queued`, `behind`), so two never pass
the memory to and fro. What a dead replay left under its name, in memory it would wait for, goes before it waits. A client's replay plays one
change's scenarios and keeps it until they are over.
A start then takes a flock
(`state/emulator-port.lock` of the main checkout) that the emulator's launcher inherits, so it is held until the emulator ends, whatever became of the start, and first ends an emulator whose launcher was killed.
A `--check` that would wait for the mobile its own run left up exits 75 and names it.
A start passes over the port, so the serial, that a live run's mobile or its check's was the last to have (`state/emulator-port.lock.<port>`
names it): adb asks no caller for a key, and a script of that run may still name the serial.

`stack/replay.py <slug>...` is the server's `replay` command: `land.py` runs it in the merged worktree. It brings up that
tree's server and each client the scenarios name (`desktop`, a member; `admin`, an administrator; `mobile`, a player; `mobile_admin`, an administrator), each when a scenario first
needs it and stopped after the last that does, runs `stack/verify.py` on them, one scenario after another, those that play on the phone first,
since another run may wait for it. The changes go by what is known of them
(`turns`): first what the last replay of the same change (the `.failed` of its check or its landing) refused, then what has no pass on any earlier tree of it (the trees
`state/steps.jsonl` names for it, their passes in `state/ok`), then what passed, the latest tree's last; each of these on a server and clients of their own, so its comparisons
too are told before the next. All are played on the tree that lands; with nothing known, and by hand, they are played together. The results are printed in the order the changes were given. It leaves nothing up but the tree's image: `stack/server.py up <slug> <tree>` plays it by hand.
`stack/replay.py <change>/<scenario>...`, run in a worktree a check built, plays those scenarios alone, as a landing does.

**Each scenario starts at a first login**, so it reads the same alone, beside its change's others and in a batch, and none resets what
another left on the account. Before a scenario plays on a client an earlier one played on:

- `stack/desktop.py again <name> <port>` puts back what the client keeps itself (its window mode, by which the server picks the
  gameframe, and its camera), logs it out (an administrator the server keeps in for a fight is first moved out of it, and asked again once the client has loaded the map there: one logged out
  while it loads a map stays in a game with no server until it calls the connection lost), closes the chatbox the client keeps at its
  login screen (its scripts run once more at the next login and would send a chat filter; `/chatbox/closed` of stack/DevtoolsOwner.java), removes its character once the logout's save is written (the account keeps its
  rights; all else the server holds of a player goes with the character) and logs it in to a new one, from the notice such an end leaves too (`/login/page` says which page the client is on and what it reads, as a failed login does): 5 to 7 s, where a start is 25 to 45. A server command that did the same would have to name each thing a player holds, and miss the next one added.
  What the client shows then is compared with what it showed at its first login (`first` in its directory: window mode, camera,
  interfaces, tile). One that differs, or could not log out, ends with its recordings kept, and another desktop starts.
  RSProx decodes the cache anew at each login, 200 MB more held each time; stack/DevtoolsOwner.java gives each login the first one decoded, so a
  desktop holds the same however many scenarios it plays, and one whose RSProx makes it otherwise does not run.
- `stack/mobile.py again <name>` clears the app's data, puts the plugins back and signs in with a new account, an administrator's with `admin`; the emulator
  stays up: 40 s. `mobile` and `mobile_admin` are one phone.

What is of the world and of no player (a trap laid, a shop's stock, an item on the ground, a door) stays as the scenario before left it: only
a server's restart ends it, 14 s more each time, so a scenario that leaves such a thing leaves it at a place of its own.

`stack/client_replay.py <server> <slug>...` is the client's `replay` command: the APK its `./check` left in `build/check/`, on one
more mobile of that server, or, where the tree's official build (`store.sha256`) is of another game revision, of a server of its own, up and gone with the replay: the
branch `revision/<n>` of the server's repo (`server.of_revision`), whose images a sweep keeps while it is there; without that branch the replay could not run (`mobile.py start <server> as <who>`, an account new at each replay), which must install it, sign in and draw the
game before any scenario plays, each further one after a `mobile.py again`; a crash of the app or an exception the plugin host caught in the device's log is a `FAIL client/exception`
line (the log is `build/check/replay.logcat`); then the mobile is gone. On a server of its own the API probe's account
is an administrator, and a scenario's as the client it names; on the named server no account is made one, so a scenario on `mobile_admin` could not run. A tree whose network inputs (`tools/patch_telemetry.py`,
`tools/repack.sh`, `store.sha256`, and the gate on plugins' requests: `NetGuard.java`, `NetScan.java` and OkHttp's `RealInterceptorChain.java` under `host/src`) no sample has passed is sampled as well (`stack/network.py`): every name the app's uid had
resolved and every remote of its sockets, from before the install; a name that is not allowed, the app's or one whose asker was
not read, or a remote that is neither the mobile's loopback nor the relay is a `FAIL client/network` line, as is a sample that holds no socket of the app. Inputs that passed are kept in `state/stack/network-sampled`, so
a later tree that changes none of them is not sampled again.

`stack/server.py deploy` runs a commit's server on fixed ports, with `<name>`'s own keys and database. It first stops what
runs, copies the database and renames the old container; a server that does not get ready, or a deploy cut short, is answered
by putting both back. A client replay and that replacement of the server it plays on wait for each other to end
(`server.used`: `state/stack/<name>.lock`, shared by replays, a deploy's alone, freed with the process; each queues on
`<name>.turn`, so a waiting deploy goes before replays that come later). The landing has pushed and the deploy has built before it
waits. Once the new server is ready, the accounts of the harness's making are administrators no more (`server.ORDINARY`, by the form of their names, so
no other account is touched), and where one was, the server starts once more: nobody who logged in meanwhile keeps those rights. `running` reads the commit from the label of a running container, and says `on an older config` after it when the harness
would now give that server other files or container options than it was given (`server.given`: the label `hd.given` is their
digest, with what a deploy does to the accounts, `hd.game.yml` the image's own file they are made from). `hd` then lists the deploy, which replaces the server the same
way on the same commit; one with nothing changed restarts nothing. Once its server is ready, a deploy links
`state/clientscripts/<name>` to its tree's scripts: `state/clientscripts/live/` is where agents read them. While the link does not name the
tree that runs, `running` says `without its clientscripts`, and the deploy that answers makes the link and restarts nothing.

What is kept by hand, and nothing removes:

- The live server's key pair and token (`state/stack/live`) and the APK's key pair (`state/key`) are private and exist nowhere else,
  and its database (the volume `server-of-live`) has no backup: the user wants none.
- v9's server, the container `osrs-openrune` and its volume `osrs-openrune_openrune-pgdata`, is the way back: stopped, and never started
  while `server-of-live` runs. v9's records are `state/v9`.

## Verify

A repo's `replay` command runs on the merged tree with the changes to replay; the default is `stack/verify.py` on the clients
that run. `stack/verify.py <slug>[/<scenario>[@<client>]]...` runs each criterion that has `steps` on every client it names: one devtools call after another
over that client's MCP server. `{account}` in any string of a step's arguments or `expect` is the name of the account that plays it, which
each client's start prints beside its port or serial and a replay gives in `HD_<CLIENT>`; a scenario that says it where none is given is exit 75. The server changes of a replay that fail, and they alone, are played once more on a new server; what then passes is
unsteady, exit 75, neither a pass nor the dev's failure. What a change passes in the first pass is kept at once, as the empty file
`state/ok/<repo>/<tree>-<slug>-<digest of its scenarios>` (its start is land.py's `HD_PASSED`; a replay by hand keeps nothing), one with recordings once it
was compared with them, whatever another change failed. So `land.py` run again after a replay that was unsteady, refused or stopped plays the changes
without a pass on that tree, and no other. Each FAIL line of the first pass is said as `first pass: FAIL …`, and kept in
`state/stack/<worktree>.failed` until that worktree's next replay, as soon as its change was played; `land.py` passes on what its commands say line by line, so a landing that is stopped leaves them. A step fails on a tool error, a `wait_for` answered `met: false` (one inside a `run_batch` too, unless an item of the step's `expect` names that wait alone as `met` false: its `step`, from 0, tells it from another), or an answer without what
`expect` names (an object: those keys; a string: contained, or a list of its parts, in order; a list: each item is among those there). A step with an argument its
tool does not read, inside a `run_batch` too, is refused unplayed, for the tool would ignore it (the tools are those of the client that plays it, asked by its port or serial), and a `walk_to` ends on arrival. A `wait_for` counts
from the start of the last action before it, not from its own call (the devtools' mark, `McpWaitMark`): the events from there on, and a change against the values held there, so an answer that
came before the call meets it and an earlier action's does not. It lasts as long as its `timeoutMs` asks: the devtools end one call at 60 s, and `verify.py` asks an unmet one again for the
rest, which loses nothing, as an unmet wait leaves the first event that counts. Where it would (inside a `run_batch`; `ticks` and `xp`, which count from the call), more than 60 s is refused unplayed. A desktop's `walk_to` is one action, however many clicks the bridge
walks it in: each but the first says `continues`, which leaves the mark. A reading leaves the mark, and a wait that ended moves it on; so `verify.py` and the bridge see a `walk_to` arrive by
readings, never by a wait of their own. The bridge asks a
busy client again (a read, a walk's click), as while it loads a map region. A client that never answers is exit 75, with the scenario, the step and the call it was asked.
Before its server and desktops go, `desktop.unanswered` keeps what tells why in `state/unanswered/<server>-<time>/`, which the exit names: the
JVMs' stacks, their logs, both sides' sockets, Windows' memory and the kernel's log.

A desktop is asked through `mcp/endpoint.py` alone: one connection a call, which only the caller closes. Where both sides close at once, WSL's
mirrored loopback loses the FIN, and a later connect from that port, one of WSL's 4096, is never answered by a client that is well. A call no
connection was made for says so; only one a desktop took and left unanswered is called hung, past what its arguments, a `run_batch`'s steps among them, let it wait.

The step `relog` is `verify.py`'s own (`desktop_login.relog`, `mobile.relog`): a client that is in game is logged out by its button, asked again while a fight keeps the player
in, and from its login screen it is logged in to the same character. A phone's goes through its sign-in's own screens and its one tap on Play Now, once the server logged the
character out after the tap before; the app is not stopped, and another process of it than its sign-in left fails the step. One in a `run_batch` is refused unplayed.

A wait for what a server logs begins at a place in its log, the line that was its last (`server.place`), and reads from the log's end what came after that line
(`server.after`): WSL's clock is set back at any moment, so no time says which of two lines is the later.

A criterion's `quests` is the quest mode of the server it is played on, `respect-progress` where it names none. `stack/replay.py` plays those of
`assume-completed` after the rest, on a second server with clients of its own, brought up only when a change it plays has one: some 90 s more, once a replay. A
change's pass is kept once it passed in both.

A change whose scenario on a desktop reads the loot tracker's scripts is also read in the RSProx recordings of the logins it played in: a script sent before an
update of the inventory in the same tick is a `FAIL verify/loot-order@recording` line. A login is known by the name RSProx reserves as it begins
(`<name>.bin.part`), since `<name>.bin` is first written minutes in or at the logout; a login without a recording that decodes is refused with which of these it was. The official recordings have both in 1,501 ticks, the script last in every
one; the client's own history is no witness, as it notes an inventory's change after the scripts of its tick, whichever came first.

## Runs and sessions

`hd criteria <slug>` freezes what done means: `criteria.json` as the dev wrote it, with the scenarios its units produce (each starting at `--at`'s tile, `--paths` as its scope, to which the repo's `spawns`
folder is added when live places none of the unit's NPCs there: the change must place one); `hd new` takes the same flags, and a change
filed with them needs no run to have criteria. Run again, it freezes the list as `criteria.json` then has it, a unit's missing rows generated anew. It refuses a branch that holds, or held before it was reset (its reflog), a commit that neither its base, live nor a dep
holds, and names each (`facts.own_code`), a change that is live, a list that alters what an answer waived, added or edited (`facts.decided`), a step `stack/verify.py --read` refuses (a change of a repo whose check builds the client, `built`, may use a tool, an argument or a `wait_for` condition the client does not have yet: the freeze names each, and the replay refuses what the client it built lacks), and a criterion with neither `steps` nor `paths`, and no `without` or `judged` reason. Until
then the hook lets the run start no stack and edit no file in the change's worktree.
Once there is code `criteria.json` is the agreed list (`facts.agreed`) and changes by an answer alone, which writes it from that list: `hd ready`, `hd verdict`,
`hd ask` and `land.py --check` refuse another (`facts.edited`), the list offers its dev run in place of its landing, and the hook refuses a run's write to it as far as the call shows one (`hook.rewritten`).
`land.py <slug> --check --propose <file>` and `stack/replay.py <slug>/<scenario> --propose <file>` play the agreed list as the file corrects it (`facts.propose`: the text an answer
would write, in a copy beside the file, named to what they start by `HD_PROPOSED`). What passes is kept by the list it played, so it is the frozen list's once an answer has put the same there, and not before. `hd show <slug> judge` prints the last tree `land.py --check` made of the change
and how its check and replay ended, so a judge runs neither; the landing is the orchestrator's.

The list offers a judge before code, and one `land` line for all the passed changes of a repo:
they land on one check and one replay, each its own commit; a refusal splits off the changes it names, or half where it names none, and the rest land on; `land.py` derives each change's step again before
the wait for the repo's lock and inside it, so a landing asked twice is done once (exit 0, "live already") and one whose facts
moved does nothing (exit 1). `stack/dialogue.py` and `stack/shop.py` write scenarios from the wiki's transcript and stock table. `hd show` ends a brief with its
track's rules.

**What a server change's scenarios must show** (`harness/upstream.py`): `hd ready` reads the lines the change adds to Kotlin of `src/main`, as
"Upstream's rules" tells them, with a feature or none (`asked`), and the steps of its criteria (`shown`), and refuses a case that is asked and not shown,
with the file, the line and what a scenario of it holds (`CASES`). A package's members were read as they were marked; what landed is not read again.

| case | asked by a line that | shown by |
|---|---|---|
| `full` | gives an item (`invAdd…`, or the `add` and `insert` of a transaction) | `get_inventory` expecting `itemCount` 28, then an act, then a reading |
| `sale` | gives an item in a function that takes coins | the same, the last reading one of what the player is told: `get_dialogue`, `get_chat_history` or `get_widget` |
| `logout`, `teleport` | in a function or a handler that has a player, makes a region, an instance, an npc, a controller or a loc for good; or, in any, takes an item, waits, and then does more than talk | an act, then `relog`, or `::tele`, then a reading |
| `quest` | asks `QuestRequirements`, `hasCompletedQuest` or `isQuestCompleted` | a criterion with `quests: respect-progress` and one with `quests: assume-completed`, each with a reading |
| `loot` | calls the loot tracker, or rolls a drop table (`toDropList`) | `get_script_history` of a script from 7191 to 7198, on a desktop |

A reading is a `get_` or `list_` step with an `expect`. One scenario may show several cases. A case that does not apply is a criterion `{id, text, source, without:
<case>}` whose text says why; it is not judged. Written before the code it is frozen with the rest; after, it comes as a missing scenario does, by the answer
to an `hd ask --propose` whose option has the effect `correct`, which edits the criteria it names and adds those that are new. What the program cannot
see is the brief's: a gift made through a function of another file, a player's npc made by a function that names no player, whether the `::tele` is in the middle or only gets there.

## The definition

`changes/definition/<repo>.json` is a product's definition of done: units `{id, kind, source, symbols, of?, recorded?, at?, npc?,
ways?, open?, measured?, by?}`. `hd progress [track] [--gaps | --todo [gap]]` counts a unit done when its defining program measured it true,
when a change naming it is live, or when one was closed because live already passed its scenarios; a unit others are `of` is
counted by them. `--todo` lists first the units whose scenarios are generated whole.

`--gaps` is where planning looks: every undone unit in the one gap that stands between it and done, from the definition and
a read of code (`facts.gap`), and `--todo <gap>` lists a gap's units. `measure`: live's code handles its option, its
scenarios are whole and it has a place, so one replay on live settles it (`hd measure <track> [--limit n]` files each as a
change, and the premise plays them); `upstream`: upstream main's code names it and live's does not; `build`: nothing handles
its option, and it needs only its code; `place`: nothing says where it stands; `steps`: a run completes its scenarios;
`source`: no generator writes them. A unit's place is the tile a recording shows, else one live's spawn files give.

- **Revised by** `hd define <track>`, from the repo's `define` command; a landing runs it for its repo. The sources' units
  follow the sources; a unit an analysis added (`hd define <track> --unit <id> --kind --source [--symbol]... [--of <coarser
  unit>]`), one a change names and one others are `of` is never dropped.
- **The server's** (`stack/define.py`): the wiki's NPC transcripts and shop pages, the official cache's tables of quests,
  bosses, skills and minigames as osrs-mcp answers when it runs, and every option a player is recorded using on an NPC or
  scenery object in hd.yaml's `recordings`, the folder of RSProx recordings of the official game decoded to text: a recording dropped there adds its units at the next
  run. A unit's symbols are the cache's names for it, a shop's `npc` its owner. Talk-to on a dialogue's NPC and Trade on a
  shop's owner are that unit's `recorded` ({option: recordings}), not units beside it, and `at` is the tile a recording
  shows its target on when the option is used.
- **The client's** (`tracks/client/progress.py --units`): every method of every RuneLite API interface as the probe's report
  has it (`measured` is its `pass`), every opcode of the Android client's size tables and every zone sub-prot (`measured`: a
  codec is written), every core and Plugin Hub plugin (`runs` in docs/plugin-host.md). The documents are read from the
  client's live commit and the protocol from the version the fork's live commit pins, both through git: no checkout's files.
- **The probe's report.** The client's replay (`stack/client_replay.py`) runs the product's `tools/api-probe.sh` in the app
  it brought up, after the scenarios and like each of them from a first login, and keeps `state/probe/<tree>.tsv`: each method's last conclusive result (pass or
  mismatch), over the report of live's tree, or over the prepared session's (`evidence/client-api/api-probe.tsv`, `$API_PROBE`)
  before any landing left one. A method that passed on live and is now a mismatch is a `FAIL verify/api@probe` line. A
  release's replay does not probe: its tree was probed at its landing. The script also reads the client's store
  (`re/`, which git does not hold): where the build was kept and `./check` never ran, the replay links it as `./check` does,
  what a build writes there staying the worktree's own; no store is exit 75.
- **A change names its units** (`hd new --unit`, `hd criteria --unit`, `hd unit <slug> <unit>...`; refused when the definition
  has none such; `hd unit ... --off` takes one off, of a landed change too, whose units are counted done). A unit of a kind a program can write (`dialogue`, `shop`) produces the change's scenarios from its source at
  that moment, each carrying the unit's `recorded` and starting on its `at` (or `--at`): a unit no recording places is
  not filed without one. Such a change is held from its first commit until its criteria are written, so no list between
  offers a run on it.
- **A dialogue's scenarios** (`stack/dialogue.py`) are one for each way through each section of its transcript. A way that
  returns is followed: to options already shown (previous, initial, other: read, not picked; previous with nothing said since the pick is
  the menu before the one picked on, and the run's where there is none; previous2 and previous3 there are the run's where the menu picked on may be
  counted or not, as transcripts differ), on below (continues), through
  the branch of the same option above or below (played once, its first way) or from the one other place its last line is
  said, each looked up from where the page says it; one that leads back into itself, or to a place that says only the same, is the run's. A way that
  opens a shop of the definition whose `npc` is the dialogue's reads that shop's stock and title (`stack/shop.py`: each item
  under the name its own page's infobox gives, where the table lists it by a page title such as 'Thorny hedge (bagged)'; the
  title is the shop's infobox's, read without regard to case or a closing full stop), and the change names the shop's unit too.
  Another NPC's shop is left to the run, the criterion's text naming its owner. One
  received item the transcript names by its own page is read in the inventory. Any other end is named in the criterion's
  text for the run to complete. The unit carries `ways`, how many scenarios, and `open`, how many a run completes, by
  kind: those ends; `state`, a scenario of any section but the Standard dialogue or one without a name, which starts from a
  state or an act its heading names, or one past a menu with an option under a condition; `random`, a pick of the game
  that branches or says more than a line; `cases`, a condition of the transcript whose cases say more than a line (cases
  of one line each are one step expecting any of them, and the way goes on); `untalked`, every scenario where none of the cache's NPCs of the name has
  Talk-to. Where the game picks among lines, the scenario is one, expecting any of them (`expect: {any: [...]}`). An option under a
  condition is expected only where it is picked, and the criterion's text names the condition; a placeholder ([player name])
  is expected as what surrounds it. A section
  whose heading is another option of the NPC (the unit's `starts`) is opened by that option. A unit's symbols are those of
  its name that have Talk-to. `hd define` prints the sum: its largest kind is the next rule of the generator.
- **Compared with the official game** (`stack/replay.py` `beside`). When such scenarios pass, each desktop is logged out,
  the RSProx recordings of the logins its changes passed in decoded once the logout is written (`desktop.transcripts`: one JVM for all of them, stack/Transcriber.java, some
  10 s for 654), and `stack/ab.py` compares what our server sent
  after the option, and after each act that follows it up to the next option, walk elsewhere or command, with what the
  official recordings show after the same act: the interfaces opened, inventories sent, scripts run, sounds
  played and events given, which no client revision renumbers. The recordings are those the unit names and every other that
  shows an option of the same NPC or loc used, found by its number (`ab.recordings`): a shop reached by Trade is the one
  reached by Talk-to. Two acts are the same when made on the same page (its words, the player's name aside, and which of its
  buttons) or with the same item of the same interface; another button is known by its component. An option left for a walk
  or another option before anything came of it is no sighting, nor is an act followed by another before the server's next
  tick could answer, nor that other. A script, sound or inventory a recording also shows after a mere walk comes on its own
  there, and no act is said to cause it. What every official window of an act holds and ours lacks, or ours
  holds and none of them does, is a `FAIL verify/<id>@recording` line that names the act; a match is an `ok` line, which says
  how many of the acts the recordings show, and counts in the step's `compared`; a replay whose own recording lacks the
  option is a refusal; recordings that show it only walked away from compare nothing and say so.
- **Held to every recording** (`stack/replay.py` `alike`, `ab.unlike`). Whatever a scenario does, with a unit or none, what our server says in its logins on a desktop is held to all the recordings at once
  (read in some 25 s, once a replay). A message or a box of the chat of five words or more that a recording has too is as a recording has it: its capitals, punctuation and line breaks (a number is any, but for the
  commas of a thousand; a line with the player's name is not asked for its breaks), a message or a box and which, the message's type, the expression, the zoom of the same item. A line of an npc or of the player and a menu are
  held to those of a talk with the same npc alone, as others word the same otherwise. That npc is the one that spoke last in the talk, or first after it where none had, by its name, as it has a head for each of its forms; a talk ends
  where the chatbox closes with no page after it in that tick, and one with no npc's line is held to others with none. What no such recording has is held to none, and the replay says how many of a change's texts were held. And
  what the recordings show in the same tick every time, in three of them or more and five ticks or more, comes together with ours: a sound with a message, an animation and a spotanim of the player with each other.
  A difference is `FAIL verify/form@recording`; of a change that is live already it is only told, as no landing is its fix. A phone's play leaves no recording, so it is held to none. The
  numbers above are measured on the recordings, each held to the others: of 11,773 texts another one has 90 are in a form none of the others shows (a comma a later revision added, a line said twice over), of some 1,000
  things that go together 7 are apart. Held to any npc's, 95 more of some 1,970 spoken lines were held, and 21 more texts refused, each of them another npc's words or a line of the player's to another; of the 858 lines of five words or more that our
  scenarios expect, 96 were held and 81 are, the 15 being such phrases ("What do you do here?"), two of them of an npc the scenario does not name. A projectile, or a sound with an animation, is apart in one of 25 to 35, so it is the dev's to compare (`accuracy` skill).
- **The premise.** A repo's `added` command prints what the code at a commit names, with nothing built or run, read once
  per commit (`facts.held`, kept in `state/held`): the server's (`stack/code.py`) every `npc.` and `loc.` symbol, `<symbol>:op<n>`
  for each option a handler is registered for by name, and `<symbol>@x,y,plane` for each spawn. A change with no code whose
  unit upstream main names and live does not waits for upstream main to land: no run builds it. Only a change with nothing judged, no code yet and a unit whose symbol live's code already references has the step
  `premise`: `land.py <slug>... --premise` plays the scenarios of all such changes of a repo on one server of live, each
  change up to its first refused scenario, none again, and writes each result to `state/result/<repo>/<slug>-<criteria
  digest>.json` (a cache; the landing's replay writes there too). Refused, the dev fixes what is there. Passed, there is
  nothing to build: a change whose scenarios a generator wrote is closed, another waits for the user's close. A result is not
  asked again when live moves. A change whose unit live does not hold goes to its dev with no replay.


`hd --follow` prints the list, then each new line, each list from a new `hd` so that a landed harness change decides at once; it fetches the driven repos and asks GitHub, by ETag, once a minute.
The orchestrator (harness/orchestrator.sh) acts on the lines and holds no state. A run begins at its agent's first
`hd show <slug> <mode>` of a change that exists, which the hook records; one live run per change is a unique index. It ends on one line backed by
its record (`<slug>: ready <sha> | PASS | FAIL | filed <slug> | ask | handoff`; `filed` only of a change its own waits for, a package's unlanded members among them), by `hd stop`, or as lost when
its session's process is gone or when its agent, asked once for that line, stops again without it; one that waits on a background task of its own
is left alone. The hook denies agents `hd approve`, `hd close`, GitHub writes and pushes to a live branch; a call that names the mobile of
another change (its serial, in the arguments of any tool the `PreToolUse` matcher of `.claude/settings.json` names, the osrs MCP servers' among them); git that would move the harness's own checkout; and one that names a scratch folder not its run's.
Both sessions start through `harness/apart.py`, in a mount namespace where an empty read-only folder covers the user's own RuneLite on each
mount of C:, and Docker Desktop's own mounts of C:. All that a session starts inherits it and cannot undo it; the rest of C:, Windows programs
and docker answer as outside. A Windows program or a container given C: is not under it. In a session that still sees the folder the hook binds
no run and refuses an unbound agent's commands and searches, until the session is started again.
In every session the hook refuses a `find`, `du`, `rg`, `grep -r` or `ls -R` that names the root or a folder above the user's own RuneLite, and the Grep and Glob
tools given one as their path: a guard against a slip, by the command's unquoted text alone.
A call whose hook fails is refused with the hook's error (`onFailure` in `.claude/settings.json`).
The session's scratchpad is the same folder for every run of it, so each run has its own, `state/scratch/<slug>-<run>`, which `hd show`
names and `stack/sweep.py` removes once the run has ended; what a successor needs is in the change's folder, what a later change needs in `evidence/<slug>/`.
Both sessions start with Remote Control, so the user reaches them from any device. A successor starts from `orchestrator.sh` as it is then.
A session keeps the agent definitions (`.claude/agents/`) it started with: a changed procedure (`harness/brief/`) reaches the next run at
once, a changed never-list the next orchestrator.

## Publish

`hd card <feature>` records the acts and exact texts, one card for the feature's packages, each passed at the head it has now; `hd approve`, the user's, takes the card of that head alone;
`hd publish` executes the card's steps in order, each logged, and run again goes on from the first not done. It exits 0 only
with no step left, 1 where CI failed or a write was refused, and 75 where GitHub did not answer a read asked five times
(`publish.again`), with what came instead and the steps left. A refused
write spends the approval, and the next card names it. `hd` lists each comment by another on a feature's PR that no triage
recorded, whatever the package's step (`bots` in hd.yaml: the logins left out), and `hd triage` turns one into a change. That
change is marked ready only once it names what refuses the same finding next time, `hd ready --next`, kept as `refused_by` in its `change.md`. A comment
that a card at the same head already posted, word for word, is read back and not posted again.

A PR gets its comment and is marked ready once every check at its head has concluded (`publish.ci`). While none shows there, an upstream with
an active workflow is waited for, and one without has none to wait for, which the card and the publish say. A head just pushed to the fork that upstream does not
hold yet (check-runs answers 422) shows none. GitHub not answering stops the publish, the approval kept. A PR that is ready already is done.

A red check stops the publish, the approval kept, unless it is red by main's move (`publish.moved`). Upstream's formatting job checks each
file of the merge it checked out that differs from main as it is when the job runs, so what main rewrote after that merge was made
counts as the PR's; run again it checks the same merge. It is passed over when none of the files it names is changed by that merge, main has changed
each since the merge's base, and `format` leaves the files the merge changes as they are, since GitHub keeps only the first ten names. The output says of each
red check what was seen, and the step's log keeps what was passed over.

While a PR a package builds on is open (`facts.depends`: the nearest, those no other of them builds on), the publish
writes what opens its body, never `pr-body.md`, where such an opening is left out: the PRs it depends on, and, where they are of its own
repo, the link `/pull/<its number>/files/<facts.joint>..<head>` (`publish.own`). A new PR opens without the link, and the `edit`
step after it writes it with the number. `hd` then lists the PR as waiting for the merge. After it the package has a new head, so
a new card; where its head did not have to change (a PR of another repo), the card is due since the last one's text names a merged PR.

`hd replaced <feature> <feature>...` marks a feature as replaced (`replaced:`) and voids what was approved of it. Once the PR of
each feature named that builds on no other named one is open or merged (of all of them, where each builds on another), its card is,
for each of its PRs, one comment, written by the code from the parts, then the close. A part is its PR's title and number where that
is open or merged, else as text the title in its `pr-title.txt`, or its members' titles while it has none. A part's PR that opens later makes another text, so another card.

A repo with `releases` takes a feature as a release, made of one commit: live's, or its port's head. `hd` lists `land.py <package> --check` until its files are there (`land.release`): the
package's branch is put at that commit, where it stays unless a member lands that it lacks or the port's head moves; `release-notes.md` in its folder is written from
`tracks/<repo>/release-notes.md` and the titles of the changes landed since the release before it, its first line the title; the repo's check runs with `--release` in a build slot, then its replay with `--release` (`stack/client_replay.py`: a new install, a start after a force-stop,
an install over itself, its network sampled, its log clean), which records the APK's sha256; and each file `releases` names is kept in `evidence/<package>/assets/`. The ready mark is on that head. A
refusal is its failed verdict: a dev files what mends it as a member. The refusal of one made of a port is the port's, whose dev mends it there. The judge makes of the titles the few lines a user of the app reads, and holds each true of that build.
The card names each file's sha256 and refuses an APK with no record; the publish pushes the tag, opens a draft, attaches the
files, refusing one that is not the file the card named, and only then releases it. The tag is the feature's, `release/<OSRS build>-v<n>`: the build the
repo's `build` prints of the head, and n the next for that build among the releases upstream holds; another is refused. The release before it (`facts.last_release`) is the greatest smaller tag among those published and those
whose package has a head; where there is none, the last tag its head holds. `hd publish` refuses one while an older one that has a card is not published, and one published after a newer is
not GitHub's Latest.

A change whose feature is the release of an official build older than live's (`facts.never_lands`) never lands, whatever its state: `hd` lists no landing of it and `land.py` refuses it (`land.due`). As a
name can be wrong, `land.land` also refuses any merge whose official build is older than live's, but a revert. `land.py <change> --check` checks its head as it is, nothing of live merged in: its
`paths`, the repo's check, its scenarios (`land.alone`). Marked ready and passed, it is done, and its release is made of it. Once that is published its worktree goes. One that landed while its build was live's stays landed.

A repo's `news` command makes changes of what is new outside: `hd` runs it with `--due` at each pass, and what that prints is the line `news`, the command the orchestrator runs. The client's is
`tracks/client/official.py`. The build Play's public page names is read once a day into `state/play.json`; while it is newer than live's and no change is named `client-port-<build>`, the line stands,
with why the last try failed. The command downloads what Play serves with the account, verifies Jagex's signature, moves it whole into the archive, never over a file there, links the APKs of every archived build into the client's store, and then files
the port, whose feature is its release and which waits for an older port still open. Of a new major number the server's steps are `tracks/fork/track.md`'s, "A revision bump".
