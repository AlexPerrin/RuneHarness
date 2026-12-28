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

## The inverted pyramid

Every decision is made in the cheapest, most certain layer that can make it. An agent's judgment is the last resort.

<p align="center"><img src="docs/assets/pyramid.svg" width="720" alt="An inverted pyramid of four layers, widest at the top: code, check, replay, prose"></p>

| layer | decides |
|---|---|
| **code** | each change's next step; criteria a program can write from the wiki; whether live already has it; custom ids; merge, push, deploy; what an agent may not do |
| **check** | the product's `./check`; that a change touches only what its criteria name; that the criteria are steps a client can play |
| **replay** | the change's scenarios on a real server and client, compared with recordings of the official game where one shows the same act |
| **prose** | the code itself, criteria no program can write, and a review of what no program can show |

Agents' words are never evidence: only commits, trees, files, GitHub state and processes are. A step an agent repeats is moved
up the pyramid, where it costs no tokens and cannot be forgotten.

## Architecture

**A step is never remembered, it is derived.** `hd` reads the facts and prints the one step each change is due, with the command
for it. The step writes a new fact, and the next one follows from that. A landing asked for twice is done once, and a session
that dies loses no decision: the next list shows its step again.

```mermaid
flowchart LR
  subgraph facts [Facts, kept where they happened]
    F1["changes/<br/>definition, criteria, questions"]
    F2["git<br/>ready marks, verdicts, what is live"]
    F3["state/hd.db<br/>runs, cards, approvals"]
  end
  facts --> HD["hd<br/>derives the next step"]
  HD --> RUN["a run: dev or qa<br/>criteria, code, a verdict"]
  HD --> LAND["land.py<br/>merge, check, replay, push, deploy"]
  HD --> CARD["a card<br/>its exact texts"]
  CARD --> YOU{{"you approve"}} --> PUB["hd publish"]
  RUN & LAND & PUB -->|a new fact| facts
  classDef code fill:#e3ecf8,stroke:#1d4f91,color:#16202b
  classDef check fill:#dcf1ee,stroke:#0f766e,color:#16202b
  classDef prose fill:#f7e1e7,stroke:#a3324e,color:#16202b
  classDef user fill:#ffffff,stroke:#16202b,color:#16202b
  class HD,CARD,PUB code
  class LAND check
  class RUN prose
  class YOU user
```

What done means is kept the same way: each product has a list of units (a dialogue, a shop, an API method, a packet), each
naming the source that shows it in the official game. `hd progress` counts how many are true of what runs.

## Procedure trees

Blue is code, green a check, orange a replay, red an agent, white you.

### A change, from filed to live

```mermaid
flowchart TD
  FILE["file the change"] --> CRIT["freeze what done means<br/>generated, or written by the dev"]
  CRIT --> HAS{"live already<br/>does it?"}
  HAS -->|yes| CLOSED(["closed: nothing to build"])
  HAS -->|no| CODE["dev writes the code"]
  CODE --> CHECK["merge with live, check"]
  CHECK --> REPLAY["replay its scenarios"]
  CHECK & REPLAY -->|refused| CODE
  REPLAY --> READY["mark the commit ready"]
  READY --> ASK{"anything only a<br/>reader can judge?"}
  ASK -->|yes| JUDGE["qa judges it"]
  JUDGE -->|fail| CODE
  ASK -->|no| LAND["land: merge, check, replay"]
  JUDGE -->|pass| LAND
  LAND -->|refused| CODE
  LAND --> LIVE(["push, deploy: live"])
  classDef code fill:#e3ecf8,stroke:#1d4f91,color:#16202b
  classDef check fill:#dcf1ee,stroke:#0f766e,color:#16202b
  classDef replay fill:#f8ead6,stroke:#a35a00,color:#16202b
  classDef prose fill:#f7e1e7,stroke:#a3324e,color:#16202b
  class FILE,CRIT,READY,ASK,LIVE,CLOSED code
  class CHECK,LAND check
  class HAS,REPLAY replay
  class CODE,JUDGE prose
```

A check or replay that passed is reused while the tree is the same. A problem found on the way becomes a change of its own.

### From live to the public

```mermaid
flowchart TD
  LIVE(["live changes"]) -->|a feature| PR["dev packages the PR<br/>and writes its texts"]
  LIVE -->|a release| APK["build the release APK"]
  PR --> ALONE["check the PR alone<br/>on upstream main"]
  APK --> USED["replay the APK<br/>as released"]
  ALONE -->|refused| PR
  ALONE & USED --> TEXTS["qa reads the texts<br/>against the commit"]
  TEXTS --> CARD["card"] --> YOU{{"you approve"}}
  YOU --> PUBLISH["publish, step by step"]
  PUBLISH --> OUT(["upstream PR, or release"])
  OUT -->|a maintainer comments| NEW["a new change<br/>on the same PR"]
  classDef code fill:#e3ecf8,stroke:#1d4f91,color:#16202b
  classDef check fill:#dcf1ee,stroke:#0f766e,color:#16202b
  classDef replay fill:#f8ead6,stroke:#a35a00,color:#16202b
  classDef prose fill:#f7e1e7,stroke:#a3324e,color:#16202b
  classDef user fill:#ffffff,stroke:#16202b,color:#16202b
  class LIVE,CARD,PUBLISH,OUT,NEW code
  class ALONE,APK check
  class USED replay
  class PR,TEXTS prose
  class YOU user
```

[docs/PROCEDURES.md](docs/PROCEDURES.md) has every step with its id, what implements it and what it cost in logged runs.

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
harness/   hd (the list, the commands), facts, land, room, ids, upstream, publish, store, hook, apart, kpi; brief/ (a run's procedure)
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
- [CLAUDE.md](CLAUDE.md): the rules every session runs under

## Safety

- Nothing is published upstream or released without your explicit approval of the exact texts.
- Client builds never contact Jagex or RuneScape servers; every APK goes through the telemetry patch.
- Your own RuneLite profile is never read or modified: the sessions see an empty folder in its place.

## Disclaimer

RuneHarness is an independent fan project. It is not affiliated with, endorsed by or sponsored by Jagex Ltd.
RuneScape and Old School RuneScape are trademarks of Jagex Ltd. The logo is original artwork.

## Licence

[ISC](LICENCE) © 2026 Alex Perrin
