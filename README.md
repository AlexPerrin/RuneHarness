<p align="center"><img src="docs/assets/logo.svg" width="140" alt="RuneHarness logo"></p>

<h1 align="center">RuneHarness</h1>

<p align="center"><b>Armour for your changes: build, verify, ship.</b><br>
An agent harness that takes code changes from idea to merged PR or release, with a human approving every public act.</p>

<p align="center"><a href="LICENCE">ISC licence</a> · Python 3 · SQLite</p>

---

RuneHarness coordinates Claude Code agents that work on two products, overnight and across days, and publishes their
work only when you say yes.

| product | repos |
|---|---|
| **Client**: RuneLite plugins inside the official OSRS Android app | [RuneLight](https://github.com/AlexPerrin/RuneLight) |
| **Server**: the [OpenRune](https://github.com/OpenRune) test server, with contributions sent upstream | [OpenRune-Server](https://github.com/AlexPerrin/OpenRune-Server), [-Central-Server](https://github.com/AlexPerrin/OpenRune-Central-Server), [-FileStore](https://github.com/AlexPerrin/OpenRune-FileStore) |

It is neither product's code; it is the machinery that moves their changes to their live targets.

## How it works

1. **Agree what "done" means.** The **qa** agent (the evaluator) writes the criteria before any code exists.
2. **Build.** The **dev** agent (the generator) implements the change in its own worktree and submits a commit.
3. **Check.** Track scripts build, test and bring the stack up; the **qa** agent judges the result against the criteria.
4. **Approve.** Each public act (an upstream PR, a comment, a release) is shown as one card with its exact texts.
5. **Publish.** On your approval the harness publishes exactly that card, nothing else.
6. **Iterate.** Maintainer feedback becomes a new change on the same PR.

Every decision, verdict and approval is a row in one SQLite ledger. Agents' words are never evidence; only commits,
trees, files, GitHub state and processes are.

## Roles

| role | does |
|---|---|
| **driver** | your console: shows cards and questions, does what you say, nothing on its own |
| **orchestrator** | the autonomous loop: spawns runs, supervises them, restarts when drained |
| **dev** (generator) | builds a change on one track |
| **qa** (evaluator) | writes the criteria, then judges the head; never writes the code it checks |
| **reader** | read-only lookups for a run |

## Layout

```
harness/   hd.py (the commands), store, observe, decide, act, publish, kpi, hook
tracks/    one directory per repo: build, up, down, gate, ship, measure, log, test
mcp/       osrs-mcp (cache, wiki, gamevals) and the devtools front for mobile and desktop
.claude/   agents and skills
docs/      PROBLEM, REQUIREMENTS, ARCHITECTURE: the source of truth
tests/     python3 -m unittest discover -s tests
```

## Quick start

```
python3 harness/hd.py                 # a pass, then the view
python3 harness/hd.py tick --dry-run  # the view, changing nothing
python3 -m unittest discover -s tests
```

Run the loop in one terminal: `harness/orchestrator.sh`. Chat with the driver in another: `harness/driver.sh`. Each runs
in its own tmux session; run it again to reattach.
Public acts wait for your explicit approval, given in the driver console.

## Documentation

- [docs/PROBLEM.md](docs/PROBLEM.md): what the harness is for, the workflow, the goals
- [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md): requirements
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): the ledger, the state machine, the modules
- [CLAUDE.md](CLAUDE.md): the rules every session runs under

## Safety

- Nothing is published upstream or released without your explicit approval of the exact texts.
- Client builds never contact Jagex or RuneScape servers; every APK goes through the telemetry patch.
- Your own RuneLite profile is never read or modified.

## Disclaimer

RuneHarness is an independent fan project. It is not affiliated with, endorsed by or sponsored by Jagex Ltd.
RuneScape and Old School RuneScape are trademarks of Jagex Ltd. The logo is original artwork.

## Licence

[ISC](LICENCE) © 2026 Alex Perrin
