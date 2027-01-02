# The problem

What the harness is for, derived from what the work is and what the v7 and v8 runs show. docs/REQUIREMENTS.md turns this into
requirements; docs/ARCHITECTURE.md is the one solution built to them.

## 1. The work

Two products, worked on by Claude Code agents overnight and across days, with the user absent most of the time.

| product | repos | what "done" means |
|---|---|---|
| **client**: RuneLite plugins inside the official OSRS Android app | AlexPerrin/RuneLight | the change is on `main`; a release is a tagged APK the user approved |
| **server**: the OpenRune test server the client plays against, and contributions to OpenRune | the fork AlexPerrin/OpenRune-Server and the libraries it depends on, AlexPerrin/OpenRune-Central-Server (accounts, login, world link) and AlexPerrin/OpenRune-FileStore (the cache); each has an upstream under OpenRune/ | a change: live on the test server as soon as it is checked; a feature (the changes the user bundles into one PR per repo): done when upstream `main` holds it |
| **harness**: this repo | AlexPerrin/RuneHarness | live on the branch the loop runs from |

Each product is a **track**: a lane with its own base branch, its own scripts (build, bring-up, check, deploy,
publish) and its own skills (how to reverse the app, how to research accuracy, how to write a PR OpenRune accepts).

The actors:
- **the user**: defines work, decides scope and accuracy questions, approves every public act, reads everything in
  the console. Scarce: 12 approvals, 9 holds, 46 closes and 148 answers in v8's 47 hours, most answers spent
  unblocking agents from the harness itself.
- **maintainers** of OpenRune: review our PRs on their own schedule, ask for changes, merge. One feature per PR, no
  deferral, few tests, rules revised at any time. Each PR is squashed into one commit, so one that builds on another is opened while that one is open and says so: "Depends on #N, which should be merged first." We have no write access to their repos.
- **agents**: Claude Code sessions. A **dev** writes what "done" means from the sources, has it frozen, and builds the
  change to it in one run; a **qa** judges only what no program can show; a **reader** looks things up for them; the
  **orchestrator** is the one long-lived autonomous session, the meta level over every track: it spawns the others
  and, seeing all of them, detects and corrects an agent that misbehaves; the
  **driver** is the console the user chats with: it shows what needs the user and does what the user says, one-off
  changes included, and nothing on its own. Both are panes of the user's terminal; every run's transcript is open in
  the orchestrator's.
- **scripts**: build, bring the server and clients up, deploy, check, publish. They block on facts and return results.
- **the world**: git remotes, GitHub, docker, an Android emulator and RuneLite desktops on Windows, reached from WSL.

## 2. What the runs show

v7 (6 days, 132 runs) and v8 (47 hours, 844 runs, 11,800 events) were measured from their own records. The findings that
shape the problem:

- **A change's life is mostly waiting.** v7: 30% waiting on maintainers, 30% waiting for someone to spawn the next
  run, 21% queued behind other changes, 10% waiting on the user, 5% an agent working. v8 cut the spawn wait from a
  median 11 minutes to 0.5 by giving the orchestrator a watch and a one-line spawn.
- **Agents re-derive what nobody wrote down as a script.** v7 devs spent 52–148 tool calls bringing a server and
  clients up before the first edit, 12% of all calls polling; one run read 205M tokens. v8's track scripts cut
  calls-to-first-edit to 15 and polling to 7%.
- **Agents cannot judge their own work.** Of 108 v7 review findings, 68 repeated an earlier round's rule; the dev
  fixed a defect where it was named, not as a rule across the diff. v8's contract, agreed before the code, made the
  first verdict PASS on 19 of 29 judged changes; the one change without a usable contract (Hunter, #408) failed ten
  rounds. The evaluator run is the costliest thing in the system: median 121 turns and 12M tokens.
- **Agents' words are not evidence.** A dev's "handed over at sha" was refused 29 of 98 times in v7 because the ref
  was not there. Everything that counts is a commit on a ref, a tree, a file, GitHub state, a container, a process.
- **Decisions re-derived from the live world break when the world moves.** v8 compared the user's approval against
  texts recomputed from the live PR; after the carry edited the PR, its own approval no longer matched and a stopped
  carry could never resume (goblin-367, finished by hand). Keys that hashed the checker's code re-ran 150 of 275
  gates on unchanged trees and withdrew approved cards five times.
- **The harness eats itself when its own repair loop is unbounded.** v8's monitor agent, running continuously with
  an open mandate, filed 331 harness changes in 47 hours; 38% of its findings were regressions of an earlier harness
  ship; the harness took 55% of all runs and 38% of all tokens, and interfered with dev and qa work. Nearly half of
  the user's 148 answers were about the harness.
- **State without a schema rots.** v8 kept ~40 kinds of JSON files: answers without their question, kinds read from
  text prefixes, strikes counted from file times, two writers ending one run twice. Half the monitor's findings traced
  to this.
- **A session can vanish at any moment** (usage limit, WSL restart, compaction, a closed terminal) and its agents die
  with it. Nothing may depend on a session staying alive, and a headless session is invisible to the user, who
  watches every session.

## 3. What a harness is for

Agents are stateless, fallible workers with finite context that act only inside a turn. The world is slow, shared
and stateful. The user is scarce and holds authority. The harness stands between them with four jobs:

1. **Memory.** Hold what agents cannot keep across runs: what is wanted (the change), what "done" means (the
   criteria), what was decided (the user's decisions, maintainers' findings), what was verified (results bound to
   the exact tree or commit they checked), what exists (clones, builds, servers, clients). Every run starts where the
   last ended, and nothing is re-derived from the world once it has been decided.
2. **Hands.** Do by script what agents do badly by hand: build a tree, bring a server and clients up, deploy, run the
   checks, publish a PR or release. Know-how is encoded once and blocks on facts; agents read rules and results.
3. **Gate.** Verify what agents cannot judge about their own work, cheapest first and each check once: scripts, then
   an independent evaluator, then the user for the two acts that are public. Each verdict binds to the artefact it
   judged and is void when that moves.
4. **Tempo.** Notice that a fact changed and start the next step at once, with no person watching: a dev done →
   check it; a check passed → review it; a review passed → show the user; a yes → publish; a maintainer wrote →
   a new criterion → a dev. The user's attention is spent only where authority or taste is needed.

Everything in docs/ARCHITECTURE.md serves one of these four. A mechanism that serves none is removed.

## 4. The workflow

One loop serves every track. What differs by track is what the checks are and where a change ends.

```mermaid
flowchart LR
  N([hd new: a change]) --> G{generated<br/>criteria?}
  G -->|yes| U{live's code<br/>holds its unit?}
  G -->|no| S[dev run: criteria from the sources,<br/>frozen by hd criteria]
  S --> U
  U -->|no| D
  U -->|yes| PR{its scenarios<br/>on live, once}
  PR -->|pass| X([nothing to build:<br/>closed])
  PR -->|refused| D[the same dev run: code on its branch,<br/>land.py --check until it passes, hd ready]
  D --> J{anything judged?}
  J -->|yes| Q[qa run: hd verdict]
  Q -->|fail| D
  J -->|no| L
  Q -->|pass| L[land.py: merge with live, ids,<br/>check, replay, push, deploy]
  L -->|refused: a failed verdict| D
  L --> LIVE([live])
  LIVE -->|a feature or a release| K[hd card: acts and exact texts]
  K --> Y{{user: approve / hold / close}}
  Y -->|approve| P[hd publish]
  P --> M([maintainers, or the release])
  M -->|a comment: hd triage| N
```

### The rule under every step

A step is never remembered, it is derived. `hd` reads the facts (the change's folder, the marks on its commits, what is live,
the runs alive) and prints, per change, the one step that is due and the exact command or agent call for it. Whoever performs a
step (the orchestrator, the user, a second session) runs that command, and the command derives the step again once it holds
the lock for what it changes. So a step asked twice is done once, a step whose facts moved is refused, and a session killed
at any point loses nothing: the next `hd` prints what is due from what is there.

Three kinds of thing decide, in this order of preference:
- **code** makes the mistake impossible (ids numbered at the merge, a card that publishes only what it names);
- **a check or a replay** refuses it by program (`./check`, a criterion's scenario or paths);
- **a judged criterion** is read by a qa run, only for what no program can show: it says why, and costs a second run.

A change is one run unless it says otherwise. Its criteria are frozen before its code (`hd criteria` refuses a branch that
holds any, and until then freezes the list again when asked). Once there is code they change only by the user's answer or an answer the orchestrator gives to a proposed correction with
its source.

### A server change (track `fork`)

1. **Filed**: `hd new <slug> --track fork`, by the user, a planning run, a run that met a limit, or `hd triage`.
2. **Criteria**: a change names the units of the definition it makes true; a dialogue or shop unit writes its scenarios from the
   wiki, at the filing (`hd new --unit dialogue:<npc>`) or as the dev run's first act (`hd criteria --unit`). For anything else the dev run writes them first, from
   RSProx recordings and the wiki: scenarios where a client can read the result, paths for scope. `hd criteria` checks their
   form and freezes them; it refuses a branch that already holds code of the change's own, and a criterion with neither steps nor paths that does
   not say why no program can show it.
3. **Premise**: the change names its unit (`npc.herquin`). If the code on live does not hold it, there is something to build
   and no replay asks. If it does, `land.py <slug>... --premise` plays the scenarios on live once: passed, there is nothing to
   build (a generated change is closed, another waits for the user's close); refused, the dev fixes what is there.
4. **Code**: the same run works on `dev/<slug>`, a branch from upstream `main`. `land.py <slug> --check` merges it with staging
   in a worktree, numbers new custom ids, runs `./check` (lint, cache, symbols, build, the touched modules' tests, boot) and
   replays the scenarios on a server and clients of its own. FAIL lines go back to the dev until it passes, then `hd ready`.
5. **Judge**: only if a criterion is judged. A qa run reads each judged row once, from the diff and the sources, with the
   checked tree's results in its brief, and records `hd verdict`. It runs no check and lands nothing.
6. **Land**: the orchestrator runs `land.py <slug>...`, which lands every passed change of the repo on one check and one
   replay, each its own commit on staging with a `Change:` trailer, pushes, and deploys the test server. The change is done.

### A client change (track `client`)

The same six steps, with these differences. The branch starts from the client's `main`, and landing is `main` itself. `./check` is
lint (personal data on added lines), build, privacy (telemetry lines, endpoints), apk (signature, alignment, one ABI, notices)
and native (every offset inside its function). The replay installs the tree's APK on an emulator of its own against the test
server, signs in, and refuses an exception in the device's log; when the files that decide the network change, it also samples
what the app asks the network for. A client change that cannot be shown without server work files that with
`hd new --blocks <slug>` and waits for it to land.

### A client release

A release is the client's package: the landed changes that name it, `feature: release/<OSRS build>-v<n>`. A new official build on Google Play is a
line of `hd`, whose command archives it and files its port with that feature; a later release of the same build is named by a change that asks for it, and a release of an older build by its port, which is never live. Once they are live, or that port's own check has passed,
`land.py <package> --check` takes the live commit, or the port's head, writes the notes from every change landed since the release before it, builds the files with `./check --release`, and runs
`stack/client_replay.py <server> --release` (a new install, a start after a force-stop, an install over itself, the network,
the log). A package's criteria are standing and of its texts alone: a qa run judges the notes against the commit. `hd card` then shows the tag, the notes and each file by its sha256; after
the user's approval `hd publish` pushes the tag, opens a draft, attaches the files and releases it.

### Contributing a feature upstream

The user names a change's `feature`. Per repo, the feature's package is upstream `main`, or the open PRs of ours it builds on, plus its members' commits, checked,
and judged by the standing criteria of upstream's rules (one change, no deferral, every claim true of the head). `hd card <feature>`
shows every act and exact text for all its PRs; `hd publish`, after the user's approval, pushes, opens or edits the PR, waits
for upstream's checks, posts one comment and marks it ready; one that builds on an open PR says so first, and a card after that one's merge takes that away. A maintainer's comment becomes a new change of that feature by
`hd triage`; when it lands the package is built again and a new card follows, and one for each PR that builds on it once it is merged.

### Routine work no change starts

- **Upstream `main` moved, or a pin moved**: `hd` prints `land.py --from <ref> --repo <repo>`; it merges, checks and replays
  every landed change's scenarios.
- **What runs is not what is live**: `hd` prints `deploy`.
- **A closed change that had landed**: `land.py --revert <slug>`.
- **A limit met**: fixed in scope; outside it, `hd new` and the run goes on; only a blocker (`--blocks`) ends the run.
- **A question**: `hd ask` with options; the run waits on `hd answered`. The orchestrator answers what is internal; the
  driver shows the user what is theirs (scope, an accepted difference, a close).
- **A run past its context limit** hands off in `handoff.md`; the next run of the change reads it.

### The harness itself and the lab

A harness change is a change of track `harness` in a worktree of this repo, checked by `./check` (the tests), landed on the
branch the loop runs from, and deployed by merging it into the running checkout. The lab (`AlexPerrin/pr-lab`) is our own repo
as its own upstream: every step above, the GitHub ones included, runs there with no maintainer and no game.

## 5. Constraints of the world

- Only two acts are public or irreversible: a write to an OpenRune repo and a client release. The user alone
  authorizes each, as one complete PR or release they can read. Everything else is the user's own and reversible.
- A build is a function of a tree. The machine bounds how many agents, builds and clients run at once. The live test
  server and the user's own mobile exist once.
- Elapsed time says nothing about what happened; only facts do.
- Python 3.12 standard library and PyYAML; git; `gh`; WSL2 with systemd and mirrored networking; Docker Desktop and
  the Android emulator run on Windows and are started by hand.
- No mobile or desktop ever contacts Jagex. The user's own RuneLite and the tester account are never touched.
- Claude Code: a top-level session spawns agents at a turn boundary and they die with it; MCP servers and agent
  definitions load at session start; a session's context is finite; a watch can wake it.

## 6. Goals

| track | goal | measured by |
|---|---|---|
| client | 100% of the RuneLite API interface methods working in the app | the probe against the live test server, per method |
| client | a client release and a test server for each official OSRS Android build | the latest official build (its Google Play page) against our release tags |
| server | a 1:1 replica of the official server in behaviour: every unit of its definition of done true of the test server | `hd progress`: the units a live change makes true, of all the definition holds |
| harness | the same outcomes with less: per change ≤5 runs; the harness <15% of runs and tokens; <20 harness changes a day and falling; one build and one gate per tree; no approved publish lost; a pass that costs under a second when nothing moved; an agent's first edit within 10 tool calls; peak context ≤200k; each official build's protocol mapping (runs, tokens, archive to docs/protocol/<build>.md landing) cheaper than its predecessor's | `hd kpi`, queries over the ledger |

**The definition of done.** Both products are finite and known today: the client is the RuneLite API in the official app, the
server the official server. The official server is seen only from outside (the wiki, RSProx recordings, the cache, Mod posts),
so its definition is what those sources have shown so far: a list of units the harness keeps itself, each naming its source.
New analysis adds units and splits coarse ones into parts, so the total grows and the percentage approaches 100 without a
byte-for-byte end. The harness closes the loop on every unit: a program writes what done means from the source, a run builds
it, a replay shows it true of what runs, and progress counts it. The long-term goal is a RuneLite-compatible mobile client and
the test server it needs.

The user's order: the client first, with the server work the client needs (P1–P2); upstream contribution of work that
overlaps it next (P3); content upstream for its own sake is the stretch goal, P4. The held band (hd.yaml `hold`) says
which tiers run.
