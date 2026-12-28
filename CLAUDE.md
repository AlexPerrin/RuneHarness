# RuneHarness

The harness that moves changes to their live targets for two products: the client (AlexPerrin/RuneLight:
RuneLite plugins in the official OSRS Android app, APK releases) and the test server (the OpenRune fork
AlexPerrin/OpenRune-Server, its Central AlexPerrin/OpenRune-Central-Server and its cache library
AlexPerrin/OpenRune-FileStore, contributed upstream to OpenRune/OpenRune-Server, OpenRune/OpenRune-Central-Server and
OpenRune/OpenRune-FileStore). It is neither product's code.

**Docs: PROBLEM, REQUIREMENTS and ARCHITECTURE are the source of truth; PROCEDURES is the map of the steps and their logged
cost. Nothing else is kept: what is next is `hd`'s list, history is git's.**

**New session: run `python3 harness/hd.py` first (what is next), then read docs/PROBLEM.md (what the harness is for), docs/REQUIREMENTS.md
(M, H, G, A, T requirements) and docs/ARCHITECTURE.md (the parts, where each fact lives); docs/PROCEDURES.md maps every step of
routine work to what implements it, with the logged runs and the register of redundancies.** `hd.yaml`'s `drives`
names the repos this harness may push; the harness runs from `main` in the main checkout.

```
harness/   facts.py (a change, its marks, its next step)  hd.py (the list, the commands)  land.py (onto a live branch)
           room.py (build slots, recovery)  ids.py  upstream.py (AGENTS.md on a change's lines)  publish.py (card, approval, publish)  store.py (five tables)  hook.py  kpi.py (the metrics)  orchestrator.sh  driver.sh
           brief/ (a run's procedure by mode, printed by hd show)
stack/     verify.py (scenario replay)  define.py (the server's definition of done)  dialogue.py, shop.py (scenarios from the wiki)
           sweep.py (removes what outlived its owner)  code.py (what the server's code at a commit names, handles and places: one read)
           ab.py (a replay beside the official recordings)  client_replay.py (the app on a mobile, the API probe)
changes/   one folder per change, definition/<repo>.json the definition of done
check      this repo's checks: ./check [name part]
hd.yaml    the repos, and `drives`: those this harness may push
mcp/       osrs-mcp and the devtools front for mobile and desktop
tracks/    each track's rules (track.md), the client's progress and protocol scripts, the libraries' builds
.claude/   agents/ (driver, orchestrator, dev, qa, reader)  skills/ (the judgment skills)
```

The orchestrator session (`harness/orchestrator.sh`) spawns the runs; the user chats with the driver (`harness/driver.sh`).
A write to OpenRune and a client release is a card, published by `hd publish` only after the user's yes: their own
`! python3 harness/hd.py approve <feature> <head>`, or, where `!` cannot be sent, their "approve" in the driver's chat.

## Iteration protocol
docs/PROBLEM.md, docs/REQUIREMENTS.md and docs/ARCHITECTURE.md are the only source of truth. Every iteration reads them first,
reduces the work surface (fewer concepts, steps, special cases, files, knobs), and updates them last, each fact in the
one document that owns it. PROBLEM and REQUIREMENTS state the workflow in its simplest terms (agents build a complete PR → the user reviews it as text in the console and says yes → it is published upstream → maintainer feedback becomes changes on that PR), so ARCHITECTURE can change
without brittleness: every fix finds its root cause against that workflow and fixes it there, rewriting the mechanism
when the cause is in its design; a limit found is a bug of the change on its mechanism, never passed on. Code, tests, config keys and docs traceable to no requirement are removed.

## Rules
- The user's OK only for OpenRune upstream actions and client releases.
- Commits pathspec-only, authored as Alex Perrin <44126061+AlexPerrin@users.noreply.github.com>, ending with the
  Claude co-author line only (no Claude-Session line).
- Harness changes are changes of the harness track (a dev run in a worktree, a test per requirement touched) or this
  session's own commits.
- Decide on observable facts, never on time estimates; one simple mechanism over stacked rules.
- Docs state current truth only: no revision justification, history or dated rationale. A quick fix lands at once and
  is not logged; a root cause or a rewrite too large for the run is a change of the harness track (`hd new --track harness`,
  with its evidence). Docs live in docs/; CLAUDE.md and README.md are the only root docs.
- The orchestrator never enters a worktree (EnterWorktree).
- Times for the user are US Eastern.
- A commit of the harness made in a session goes from its worktree, once `./check` passes, to `main` (`git push origin HEAD:main`), then
  `python3 harness/land.py --deploy harness` from the main checkout, which also holds the local commits of `changes/`.
- The machine is remote and the user often away: WSL, Docker and tailscaled are never restarted, no memory limits are set, nothing
  builds outside `land.py` or `room.build`, and no phone starts with Windows near 1 GB free.
- The user operates no client: an agent does any client step.
- Hooks live in the committed `.claude/settings.json`, never the personal `settings.local.json`.

## Shared rules (every role, both products)
- **Evidence** goes in `evidence/<slug>/` of this repo, never a session scratchpad.
- **Testing tools over screenshots**: mobile, desktop and server state is read through the MCP data tools
  (`osrs-devtools-mobile`, `osrs-devtools-desktop`, `osrs-mcp`) and `stack/server.py log`; a screenshot only when
  no data tool answers, or as evidence of how something is drawn.
- **Accuracy**: server behaviour must match the official server; a divergence is fixed, never recorded.
- **Privacy**: no mobile or desktop ever contacts Jagex or RuneScape servers. Every APK goes through the telemetry patch with
  `OPENRUNE=1 LOCAL_AUTH=1`; the client's `./check` refuses any other. Never put the user's email or
  personal identifiers in HTTP requests.
- **The user's own RuneLite** (C:\Users\Alex\.runelite) is never read or modified.
- **Tester account**: never ::empty it, keep its GE offer (lobster), drop only items you spawned.
- **Processes**: only stop processes you started; the `stop` and `down` of `stack/` stop yours.
- **Builds** go through `harness/land.py <slug> --check`, never by hand in a clone.
- **Denied actions**: don't work around them; report them in the hand-back.
