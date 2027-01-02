# Requirements

What any solution to docs/PROBLEM.md must do, grouped by the harness's four jobs and the user's authority. Each
requirement is testable; docs/ARCHITECTURE.md names the mechanism that meets it.

The workflow they constrain: a change is defined → its criteria are generated, or written by its dev, and frozen →
the same run marks a commit ready → qa judges it only where a criterion is judged → it lands: merged with the live
branch, checked, its scenarios replayed, pushed → a server change runs on the test server. Upstream, per feature the user names: its package is checked and judged → one card → the user's
approval → publish → maintainers' findings become changes of the feature.

Knowledge goes to the highest layer that can hold it: the code (the mistake cannot be written), a deterministic check
(a program refuses it), a scenario (a replay shows it), prose (an agent must judge it).

## M. Memory

- **M1** Every decision is recorded once, by the actor that made it, bound to what it covers: a ready mark to its
  commit; a verdict to the ready mark and the criteria it judged; a decision of the user to its question; an approval
  to the card's exact acts and texts; a published step to its card. A record is void when what it covers moves, and
  is never recomputed. Only a change's next step is computed, from these records alone.
- **M2** A fact is stored once, in the repo it happened in: the code, the marks and the landing as commits and refs,
  marks never pushed to an OpenRune repo. Only facts no commit can hold (runs, cards, approvals, publish steps, the
  triage of a comment) are in the harness's store, which is typed: a kind is a column, a record cannot exist without
  what it refers to, a migration is code with a test.
- **M3** Git, GitHub and the hosts are read where they are, never copied into a record. A cache (an ETag, a tree that
  passed its checks) can be deleted at any moment without changing a decision, only its cost.
- **M4** A change is one folder of this repo, committed: its definition, its criteria with the source of each, its
  questions with their answers, its PR texts. The user reads and edits them as text and git holds their history.
  In-game proof is kept beside it, uncommitted. Nothing in either quotes another player's name or chat.
- **M5** A run's brief is its change's folder, its branch, the failed rows of the last verdict, the change's earlier
  runs, what the programs decided of its tree, its track's rules and its own procedure, printed by one command and read
  once; an agent's definition holds only what it may never do. Nothing else is written per run.

## H. Hands

- **H1** A repo we own holds the checks of its own code behind one command, `./check`; the server fork holds them on
  staging alone, as a pinned branch that only adds files, so no PR can carry them; a library's check is its standard
  build. This repo holds what spans repos: landing, publishing, the stack's bring-up, deploy and scenario replay. An
  agent runs each by one command and never reproduces its steps by hand.
- **H2** A build, its check result, its image and the deployment are keyed by the tree alone, and a tree is built and
  passes its checks at most once. The checks are in the tree, and the server's tree names the library commits it is
  built with, so nothing else can change the result. A change's scenarios that passed on a server's tree are not played on it
  again, however the replay that played them ended.
- **H3** Every script blocks on facts and says which of three things happened: passed; the change fails, with one line
  per failure naming the rule, the place and the fix; or it could not run (disk, Docker, a source down), which records
  nothing and says nothing about the change. What a program can put right by itself, a file's formatting, is put
  right on the branch before the check, in no build slot, and refuses nothing. A publish resumes from its first step not done; a landing is run again.
- **H4** Every live branch moves only by a landing: the ready commit merged with the live branch, that merge checked,
  the change's scenarios replayed on it, then one push that git refuses if the live branch moved. Nothing is live
  before that push, and a landing killed at any point and run again leaves the live branch correct. A refusal is a
  failing verdict carrying its lines. A change closed after it landed is reverted by a landing.
- **H5** Every process a run starts is the run's: stopped with it and named after its change or run. A desktop
  answers the run or the check it was started for alone, a script's own calls included; a mobile's serial goes to no other
  while a run that had it lives. No mobile or desktop contacts Jagex, checked by its bring-up.
- **H6** The test server runs staging: upstream `main`, the pinned branches and every landed server change. A server or
  library change is judged and landed on staging, so it is proved on what the test server runs. A library change is
  live once staging names its commit. A deployment is due while the commit the server reports is not staging's, or it was
  given another config than the harness writes now, or its tree's decompiled clientscripts are not at the one path agents read them from; it never recreates the server under a live run, and refuses without the
  local key pair or with a config naming a foreign host.
- **H7** An image, a tree's clientscripts, a volume, container, clone, worktree or scratch folder exists only while an open change, a live tree or a live run
  names it; a dev's worktree or commit that holds work no remote has is never removed, but named, and what a dev commits on a merge with live, a conflict's resolution or any other edit, is in each later merge of that change until it is landed or closed. The free space of the build disks is read before a build: below a set level none starts and the user is
  told compaction is due, with its commands. What outlives its owner is removed, and what no build has used for two days from the cache they share; builds never overlap past `builds`, and a
  machine stalled for memory recovers by itself: the build is ended, to be run again. A desktop or a mobile starts only
  while Windows has the memory for it, and a replay has a server only while that memory is its own; one that plays two clients at once has the memory of both before either starts. What WSL
  holds of files and Windows lacks goes back first. All that waits for a
  build, a lock or that memory goes in one order: the best tier, a landing first, then what something waits for, then the
  longest wait; for memory, a run whose server is up goes before them. The one phone goes first to what has the fewest scenarios to play on it, and a server's replay gives its client and its server back between two scenarios to
  one that waits first for what they hold and has fewer than it has left. No replay waits for memory a dead one of its name holds. A Windows program that never returns holds up no other run: it is asked again, or ends its own as the host's (75). Nothing in a build waits for a client. Nothing is limited in the memory it takes.
- **H8** The local stack is a reference OpenRune deployment: the server built and run as upstream's release is (the
  release workflow's Gradle steps and bundle, `java -jar server.jar` beside `game.yml` and `.data/`), Central embedded
  (`central.same-instance`) on upstream's ports serving the clients' config and sign-in, the cache built by
  OpenRune-FileStore (upstream's library, with our staged FileStore changes), desktops connecting through RSProx as
  upstream's README sets out, and OpenRune-Developer-Tools as the desktops' devtools plugin. A harness stand-in for what these tools do
  goes. Login works for any client: every desktop and the APK sign in by that one path, each proved on the live stack. Each
  remaining deviation is named with its reason in docs/ARCHITECTURE.md; Privacy outranks the reference.
- **H9** No one writes a custom id: a new name is numbered by the merge, and a landing gives one that clashes, or exceeds
  the client's limit, a free one, with no dev run: the name
  upstream `main` holds, as far as the merge has it, keeps its id, else the name already live. Saves key ids by name, so
  none is lost. A number is one that
  neither upstream's contributors nor the cache's growth reach. A package numbers what it adds itself, waits for no landing for it, and
  when upstream `main` takes one of its numbers its next step is a run.
- **H10** A moved pin or upstream `main` lands on staging with no dev or qa run once the merge passes its checks and
  the scenarios of every landed change replay. A conflict or a failure becomes a change. No commit of upstream `main` reaches
  staging without that replay, whatever branch brings it.

## G. Gate

- **G1** Criteria are frozen before the code, on every track: generated by a program where one fits (a dialogue, a
  shop's stock), else written by the change's dev as the first act of its run, from the definition, the accuracy
  sources (recordings, the wiki), the user's decisions and maintainers' findings, with nothing running. The freeze
  refuses a branch that holds code of the change's own, or held it before it was reset, and names it; a step no client can play as written, and a criterion that carries neither
  steps to replay nor paths to hold without saying why no program can show it. Each names its source. Until the
  branch holds code the dev may freeze the list again, but not over what an answer decided. A package's criteria are standing, of its texts. Once there is code a criterion is added, waived
  or edited, how its scenario gets there too, only by an answered question, and that voids the verdict. A proposed correction can be played before it
  is asked for, and what it passes does not count for the frozen list. A landed change never reopens: new scope is a new change.
- **G11** What upstream's reviews find most of what a player does is shown by a server change's scenarios wherever its own lines ask it: a full
  inventory, a logout and a teleport in the middle, both quest modes, the loot tracker. A program reads the lines and the steps and refuses the
  ready mark for a case that is neither shown nor said, with why, not to apply.
- **G7** The harness keeps each product's definition of done itself: a committed list of units, each with the source that
  shows it in the official game, written by programs over the sources and revised by any analysis that finds a finer truth.
  A unit the sources show follows them; one an analysis added or a change names is never dropped. A change names the units
  it makes true. Progress is the share of units a live change makes true or the defining program measures true of what is
  live, computed by the harness from its own facts; no page another project maintains decides it.
- **G8** Whether there is anything to build is asked of the code before it is asked of a server: only where live's code
  already names a unit's symbol are the change's scenarios replayed on live, once, to learn whether what is there also
  does what is asked.
- **G9** A replay is validated against the official game wherever a recording shows the same act: what our server sends
  after it is compared, by program, with what the recordings show the official server send; and what it says, whatever the
  act, is written and shown as a recording that has the same words shows it.
- **G10** A unit's scenarios are written by a program wherever its source says what happens; what a program cannot write
  is counted by kind, so the next rule written is the one that completes the most. Every undone unit is in one gap, read
  from the definition and the code with nothing run, so planning picks the cheapest work first and nothing is built that
  live or upstream main already has.
- **G2** Cheapest first: the checks run on the merge with the live branch before a commit is marked ready, scenarios
  before judgment, and a change with nothing judged is one run. qa judges only what neither can express, never passing
  a criterion it did not check, runs no check or replay of its own, and compares a scenario its dev wrote with the
  source it cites. The run that judges is never the one that wrote the code. A check that also fails on the live branch is reported apart
  and is not the change's.
- **G3** A failing verdict lists the dev before anything is judged again. The dev answers it with a new commit, or by
  marking the same commit ready again when an environment fact it failed on is fixed. A failure in a text alone is
  fixed in place, without a dev run.
- **G4** An upstream PR is a feature's package, self-contained: upstream main (or the PR's published head) plus its
  member changes' commits in dependency order, none missing, not squashed, no commit of another PR but those it builds on, no pin and no fork-only change;
  upstream's own jobs, its nightly build and boot included, pass on that head alone before its card, its texts are judged against
  its net diff. A member depending on another feature's change holds only the package, never the dev work, and only until that
  feature's PR is open at the head its package has now, or merged. The package's branch then holds that head, or that merge, and takes each later one by a
  merge, never a forced push: that merge once the PR is merged, and a new head of an open one only while the package is not published or with
  another update it needs (a member, a conflict with upstream main, a number main took, a red check), so no push brings its readers nothing new; what is checked and counted as its own is the rest; and it is never
  published while such a PR is behind its package. Upstream squashes a PR into one commit, so while such a PR is open the publish
  opens its body with "Depends on #N, which should be merged first." and a link to its own changes alone, and marks it ready as any other. With
  no new head it waits for that merge with no card. Then it takes upstream main, its diff is its own files alone, and its card takes that opening away. A conflict applying a member is the package's dev step.
- **G5** A check is proved before it is relied on: it refuses a real commit that broke its rule and passes commits qa
  passed. A harness change is proved by its tests, and one to landing or publishing by killing it at each step and
  running it again.
- **G6** Every failure closes at a layer: the fix of a failed verdict, a fault or a maintainer's finding adds a check or
  a scenario that refuses it, or a code change that makes it impossible, and names which: for a maintainer's finding, before its change is ready, and "none" with why is an answer. Prose needs a stated reason.
  A rule leaves the prose when its check lands.

## A. Authority

- **A1** Only a write to an OpenRune repo and a client release need the user. Each is one card in the driver's
  chat: every act in order, each exact text, the verdict, the evidence, and the three commands. A release's card names
  the commit it is made of, the tag (`<OSRS build>-v<n>`, counted per build; no version of our own), the notes and each attached file by
  its digest, and the publish attaches those files alone. A feature's card
  covers every sister PR (one per repo), and its one approval publishes them all; a member added or changed after a
  publish makes a new card whose one comment covers the net change: every push to an open PR has one, and a new PR none, its body says it all. An id on an open PR changes only by a card.
  A PR that others replace is closed by a card, its one comment listing them, once the PR of each that builds on
  no other of them is open or merged.
- **A2** `hd approve <feature> <head>` is the user's alone: their own `!` command, or, in a remote session where `!` cannot be
  sent, their word "approve" in the driver's chat, which the driver runs for that card; it copies the card into the approval. The publish
  executes the approval's steps with its texts, logging each, resuming from the first not done, and nothing else. A
  new head or text makes a new card. `hd hold` hides a card; `hd close` ends a change. Agents cannot run approve or
  close.
- **A3** What another writes on an open PR of ours, a maintainer or a bot that reviews, is listed whatever its package waits for, but for
  the logins `hd.yaml` names, which only report; the driver triages it as a finding, an ask of the user, or an acknowledgement;
  a finding is a new change of the PR's feature carrying it as a criterion, which lands on staging before the PR is
  packaged again; one comment per published head answers every finding; CI is never re-run at a head but by the
  user's word. A check that is red only because upstream main moved after the merge it checked was made is not the package's: the publish says so and goes on.
- **A4** A question to the user carries typed options, each with its effect (a dependency, a waived or added criterion, an
  accepted difference, a close, a repo move, an act only the user may take); the decision takes one option or several
  and applies each effect. A run names its recommended option; an internal one (a dependency, a waived or added criterion,
  a close, a repo move, the change's scope) is taken by the orchestrator without the user. Only the user's decision accepts a
  difference from the official game, writes an upstream text, bundles a feature, takes a user's act or decides an
  ask with no recommendation; the orchestrator notifies the user of such a question, and of a card, the moment `hd` lists it.
- **A5** The user's standing holds (a track held from upstream, a priority band held) are records the loop obeys
  until the user lifts them.
- **A6** The user decides every bundle: a change's `feature:` is set only by the user (their definition or their
  answer to a proposal an agent asked); a change without one is fork-only and carries no upstream work. The one the harness sets is
  the release of an official build's port, which is no bundle and still ends in a card.
- **A7** A build Google Play serves and live is not made from leads, with nobody asking, to its archived APKs and a filed port, and a landed port to a
  release's card. Its notes, build and replay are a program's; only what the notes say to a reader is judged. A change that lands between two builds makes
  no release: one that should names it. Play's public page is read once a day, the user's account used for a download alone, and what fails is a line of `hd`.
- **A8** A release is made of one commit, on a server of its build's revision, and says what changed since the release before it: the greatest smaller tag among those
  published and made. The commit is live's; for an official build older than live's it is the head of the change that ports the client back to it, which never
  lands, whatever its state and whoever asks. Releases are published in their order: none while an older one that has a card is not out.

## T. Tempo

- **T1** The list of next steps is computed from the change folders, git and the store whenever it is asked for, and
  computing it changes nothing. A line's step and the head it names are of one read. A finished run wakes the orchestrator at once; what cannot call us (git remotes,
  GitHub) is asked in turn, a GitHub read costing no quota while nothing moved. Only lines that changed are shown.
- **T2** Any process may die anywhere: the next list is computed from what was recorded, and shows the interrupted
  step again. Nothing is decided from elapsed time.
- **T3** A run ends only by its own hand-back (one line, checked against its record), the orchestrator's stop, its
  change's close or its session's death. A change filed beside its own does not end it; one its own waits for does. At the context limit a run hands off to a successor listed at once.
- **T4** Runs are bounded by one count, and a change has at most one live run; priority is the user's tiers P0–P4 with a
  held band (their order: the client and the server work it needs, then overlapping upstream work, then content for its
  own sake); harness changes first, then feature packages, then new content; a change takes the best tier of the changes
  it blocks. A change waits until its dependencies have landed, and until the test server runs them where the change is
  off the server tracks.
- **T5** The orchestrator is a visible session with the lifecycle of a run: shown only what is new since its last view,
  drained when its context nears the limit or its definition moved, ended by its own exit, replaced by a supervisor; it
  holds no state, spawns what `hd` lists, runs the landings and deployments `hd` lists that no run is on, inspects every
  run's transcript, processes and stack, corrects or stops an agent not moving its change toward its brief, and never
  chats or waits on the user. The driver is the console the user chats with: it shows cards and questions and does what
  the user says, nothing on its own.
- **T6** A harness defect is a change, filed by the run or session that met it, with its evidence. A fact about the host
  (low disk, a stale container, the test server behind staging) is a line computed each time and gone when the fact is.
  No agent runs to look for problems.
- **T7** `hd` prints runs to spawn, landings, deployments, waits with their reason, cards, questions, triage lines, live
  runs with how many each change has had, and goals, all derived. Harness metrics are a script outside the loop, over
  a named window of recent runs: each run's time, tokens and validation steps, and for each change the layer (check,
  replay, judgment) that found each failure.
- **T8** A goal is measured whenever its target's tree moves; a goal below target with nothing open lists one dev
  run in plan mode, which files changes and no code. A goal's number moves when a unit it counts lands.

## Acceptance

`python3 -m unittest discover -s tests`: the next step over change folders and a throwaway git repo; a landing killed
at each step and run again, and two at once; the publish over a fake GitHub transport; the hook's JSON. Each check of a
product repo refuses the commit it was written for (G5).
Live checks: a harness change lands through its own loop (H4); an upstream merge with a clashing id lands with no agent
run (H9, H10); a library change goes live as one staging commit (H6); an upstream change reaches a ready PR after one
approval and a publish killed after its push resumes (A2); a maintainer finding reaches a new PR comment through the
loop (A3).
