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

1. **Define done.** Each product has a definition of done the harness keeps itself: a list of units (a dialogue, a shop, an
   API method, a packet), each with the source that shows it in the official game (the wiki, the cache, RSProx recordings).
2. **File a change.** A change names the units it makes true. Where a program can write them, its scenarios come from the
   unit's source at the filing.
3. **Build.** One **dev** run freezes the criteria, builds the change in its own worktree and marks a commit ready.
4. **Check and replay.** The landing merges the commit with the live branch, runs the repo's checks, replays the scenarios on
   a real server and client, and compares what the server sent with official recordings. A **qa** run judges only what no
   program can show.
5. **Approve and publish.** Each public act (an upstream PR, a comment, a release) is one card with its exact texts,
   published only on your yes.
6. **Iterate.** Maintainer feedback becomes a new change on the same PR.

The harness follows an inverted pyramid: code decides before a check, a check before a replay, a replay before an agent's
prose. Agents' words are never evidence; only commits, trees, files, GitHub state and processes are.

## Roles

| role | does |
|---|---|
| **driver** | your console: shows cards and questions, does what you say, nothing on its own |
| **orchestrator** | the autonomous loop: spawns runs, runs every landing and deployment |
| **dev** | writes a change's criteria, then builds it |
| **qa** | judges the criteria no program can show; never writes the code it checks |
| **reader** | read-only lookups for a run |

## Layout

```
harness/   hd.py (the list, the commands), facts, land, ids, publish, store, hook, kpi; brief/ (a run's procedure)
stack/     the test server, desktop and mobile; scenario replay; the definition and its generators
changes/   one folder per change; definition/ holds each product's definition of done
tracks/    each repo's rules and scripts
mcp/       osrs-mcp (cache, wiki, gamevals) and the devtools front for mobile and desktop
.claude/   agents and skills
docs/      PROBLEM, REQUIREMENTS, ARCHITECTURE: the source of truth; PROCEDURES: every step and its logged cost
check      this repo's checks
```

## Quick start

```
python3 harness/hd.py            # the list: each change and its next step
python3 harness/hd.py progress   # how much of each definition of done is true of what runs
./check                          # every test, over throwaway repos
```

Run the loop in one terminal: `harness/orchestrator.sh`. Chat with the driver in another: `harness/driver.sh`. Each runs
in its own tmux session; run it again to reattach.
Public acts wait for your explicit approval, given in the driver console.

## Documentation

- [docs/PROBLEM.md](docs/PROBLEM.md): what the harness is for, the workflow, the goals
- [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md): requirements
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): the parts, where each fact lives
- [docs/PROCEDURES.md](docs/PROCEDURES.md): every step of routine work, what implements it, what it cost
- [docs/HANDOFF.md](docs/HANDOFF.md): what is built and what is next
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
