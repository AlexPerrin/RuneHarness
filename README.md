<h1 align="center">
  <img src="docs/assets/logo.svg" width="150" alt=""><br>
  RuneHarness
</h1>

<p align="center"><b>Armour for your changes: build, verify, ship.</b></p>

<p align="center">
An agent harness for <a href="https://claude.com/claude-code">Claude Code</a> that takes a change from an idea to running software.<br>
Agents write the code. Programs prove it on a real server and client. Nothing goes public until you say yes.
</p>

<p align="center">
  <a href="#usage">Usage</a> ·
  <a href="#repositories">Repositories</a> ·
  <a href="#the-inverted-pyramid">How it decides</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#procedures">Procedures</a> ·
  <a href="#licence">Licence</a>
</p>

---

## Usage

> [!NOTE]
> RuneHarness runs one setup today: Linux under WSL 2, with the clients on the Windows side. The paths in `hd.yaml` and some of
> the scripts in `stack/` are that machine's, so expect to adapt them to yours.

### You need

- [Claude Code](https://claude.com/claude-code), `git`, `tmux`, and the [GitHub CLI](https://cli.github.com), signed in
- Python 3 with PyYAML
- Docker, for the test servers
- To replay changes: RuneLite and RSProx on Windows, and an Android emulator
- To build the client and the server: what [each repository](#repositories) asks for

### Start it

```sh
git clone https://github.com/AlexPerrin/RuneHarness && cd RuneHarness
./check                    # the harness's own tests
```

Point `hd.yaml` at your clones, and list under `drives` the ones it may push. Then start two sessions, each in a terminal of its own:

```sh
harness/orchestrator.sh    # does the work: starts agents, lands and deploys changes
harness/driver.sh          # talks to you
```

Both run in `tmux` and can be followed from your phone. Run the same command to come back to one.

### Work with it

You only talk to the **driver**, in plain words:

| You say | What happens |
|---|---|
| "What's next?" | It shows what is running and what waits for you |
| "Snares stay on the ground after they collapse, fix it" | It files a change, and an agent picks it up |
| "Show the card" | You see exactly what would be made public, word for word |
| "Approve" | That card is published, and nothing else |
| "Hold it" or "Close it" | The work waits, or ends |

Work lands on your own test server without asking. A pull request, a comment or a release always waits for your yes.

The same is there on the command line:

```sh
python3 harness/hd.py                 # every open change and its next step
python3 harness/hd.py progress        # how much of each product is done
python3 harness/hd.py card <feature>  # what a publish would post
```

### Who does what

| Role | What it does |
|---|---|
| **You** | Decide what is wanted, answer questions, approve what goes public |
| **Driver** | Your console. Does what you say, and nothing on its own |
| **Orchestrator** | Runs the loop: starts agents, lands and deploys their work, stops one that goes astray |
| **Dev** | Writes down what done means, then builds it |
| **QA** | Judges what no program can show, and never its own code |

## Repositories

RuneHarness builds two things together: a mobile client that runs RuneLite plugins, and the test server it plays on.

| What it builds | |
|---|---|
| [RuneLight](https://github.com/AlexPerrin/RuneLight) | RuneLite plugins inside the official Old School RuneScape Android app |
| [OpenRune-Server](https://github.com/AlexPerrin/OpenRune-Server) | The test server. A fork of [OpenRune/OpenRune-Server](https://github.com/OpenRune/OpenRune-Server) |
| [OpenRune-Central-Server](https://github.com/AlexPerrin/OpenRune-Central-Server) | Accounts, login and the world link. A fork of [OpenRune/OpenRune-Central-Server](https://github.com/OpenRune/OpenRune-Central-Server) |
| [OpenRune-FileStore](https://github.com/AlexPerrin/OpenRune-FileStore) | The game cache library. A fork of [OpenRune/OpenRune-FileStore](https://github.com/OpenRune/OpenRune-FileStore) |

| What it builds with | |
|---|---|
| [RSProt](https://github.com/blurite/rsprot) | The network protocol library the server uses, through [our fork](https://github.com/AlexPerrin/rsprot) with the Android protocol |
| [RSProx](https://github.com/blurite/rsprox) | The proxy desktop clients connect through. Its recordings of the official game are what a replay is compared with |
| [OpenRune Developer Tools](https://github.com/OpenRune/OpenRune-Developer-Tools) | The RuneLite plugin that lets an agent drive and read a desktop client |
| [RuneLight devtools](https://github.com/AlexPerrin/RuneLight/blob/main/tools/devtools_mcp.py) | The same for the Android app |
| [osrs-mcp](https://github.com/OpenRune/OpenRune-Server/tree/main/tools/osrs-mcp) | Wiki, cache and symbol lookups for agents |
| [RuneLite](https://github.com/runelite/runelite) | The desktop client, and the API that RuneLight implements |

## The inverted pyramid

Agents are capable, but they forget, they repeat work, and they cannot judge their own results. So every decision goes to the
cheapest and most certain layer that can make it, and an agent's judgment carries only what is left.

<p align="center"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/pyramid-dark.svg">
  <img src="docs/assets/pyramid-light.svg" alt="An inverted pyramid of four layers, widest at the top: code, check, replay, prose">
</picture></p>

| Layer | What it decides | What it costs |
|---|---|---|
| **Code** | The next step of every change, whether there is anything to build, the merge, what gets published | Under a second |
| **Check** | Whether it builds, passes its tests, boots, and touches only what it said it would | Minutes of machine time |
| **Replay** | Whether it works when played on a real server and client, and matches recordings of the official game | Minutes of machine time |
| **Prose** | The code itself, and what no program can show | All of the tokens |

When an agent does the same thing twice, that step moves up:

| Step | It was | It is now |
|---|---|---|
| Say what a dialogue or shop must do | An agent's run | Generated from the wiki |
| Find out if there is anything to build | An agent reading code | One read of the live code, then one replay |
| Review a change | An agent, every time | Only where no program can decide |
| Test a release on a device | Two dozen steps by hand | One command |

## Architecture

**A step is never remembered, it is derived.** `hd` reads the facts and works out the one step each change is due. Doing that step
writes a new fact, and the next step follows from it. Ask for a step twice and it is done once. End a session at any point and
the next one picks up from what was recorded.

<p align="center"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/architecture-dark.svg">
  <img src="docs/assets/architecture-light.svg" alt="Facts feed hd, which derives the next step; an agent run, land.py or hd publish performs it and writes a new fact">
</picture></p>

| Part | What it does |
|---|---|
| [`harness/`](harness) | `hd.py` derives the steps, `land.py` is the only way onto a live branch, `publish.py` carries out what you approved |
| [`stack/`](stack) | Brings up a test server and its clients, plays the scenarios, and compares them with the recordings |
| [`changes/`](changes) | One folder per change, and each product's definition of done |
| [`tracks/`](tracks) | The rules and scripts of each repository |
| [`mcp/`](mcp) | The tools agents use to look things up and to drive the clients |
| [`.claude/`](.claude) | The agents and their skills |

**Done is a list.** Each product is split into units, such as a dialogue, a shop, a packet or an API method. Each one names the source
that shows it in the official game: the wiki, the cache or a recording. A unit counts once it is true of what runs, and
`hd progress` keeps the score.

## Procedures

Most of a change's life needs no agent. Programs check that there is something to build, one agent builds it, and programs
land it.

<p align="center"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/loop-dark.svg">
  <img src="docs/assets/loop-light.svg" alt="The loop for one change: programs before any agent, one dev run, then the landing">
</picture></p>

Different work takes a different route. The costs are from logged runs.

<p align="center"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/routes-dark.svg">
  <img src="docs/assets/routes-light.svg" alt="Seven routes work takes, each a chain of steps coloured by layer">
</picture></p>

A maintainer's comment on a pull request becomes a new change, and takes the same route back.

**Read more:** [the problem](docs/PROBLEM.md) · [requirements](docs/REQUIREMENTS.md) · [architecture](docs/ARCHITECTURE.md) ·
[every procedure and its logged cost](docs/PROCEDURES.md)

## Disclaimer

RuneHarness is an independent fan project. It is not affiliated with, endorsed by or sponsored by Jagex Ltd, RuneLite or OpenRune.
RuneScape and Old School RuneScape are trademarks of Jagex Ltd. The logo is original artwork.

The clients it builds and runs are for private test servers, and never contact Jagex or RuneScape servers.

## Licence

[ISC](LICENCE) © 2026 Alex Perrin
