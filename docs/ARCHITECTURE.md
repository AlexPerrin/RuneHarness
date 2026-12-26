# Architecture

The solution to docs/PROBLEM.md that meets docs/PRD.md. Vocabulary: a **change** (a committed definition) has
**criteria** (scripted or judged); a dev **submits** a head; its **candidate** is base + dependencies + head (on a
track that deploys the test server, its staging in place of base), built once; **jobs** (build, gate, deploy, ship, publish) are keyed by the tree they run on; the test server runs
**staging**; qa records a **verdict**; a change names its **feature** (the user's PR bundle), whose **package** per
repo is upstream main plus the member changes' commits; a public act (a feature's PRs, a release) is a **card** the
user turns into an **approval**, which the harness **publishes**; a client or harness change **ships** by fast-forward; a run **asks** and the user **answers**;
the pass raises **alerts**; everything is a row in the **ledger**.

## 1 Files

```
harness/hd.py          the commands (§8); argparse, one function each
harness/store.py       the ledger: schema, migrations, the Ledger read view; the only module that opens state/hd.db
harness/observe.py     world → ledger: fetch, refs, landed, GitHub (ETag), processes, docker, alerts
harness/decide.py      ledger → Step: next(change) over ordered guards, plan() for the pass; no subprocess, no clock
harness/act.py         Step → world: candidates, keys, jobs in systemd scopes, staging merges, briefs, the wake
harness/publish.py     the card (recorded acts and texts) and the publish (logged steps, resume)
harness/kpi.py         hd kpi: one query per harness goal metric
harness/hook.py        SessionStart/End (the orchestrator's session), PreToolUse/PostToolUse (bind a run on its brief, the
                       denials, the scope line, the context limit), SubagentStop (the hand-back line)
harness/orchestrator.sh  the supervisor (§13)
harness/driver.sh      the driver's console (§13)
.claude/roles/         the session settings of each role: the plugins, project MCP servers and skills it does not load (§13)
hd.yaml                repos {name, path, base, prefix?, upstream?, remote?, pins? (branch or {branch: superseding slug})}, builds, free, agents, context_limit, hold
tracks/<repo>/         track.sh (recipe | build | up | down | gate | ship | measure | log | test), track.md (rules, seed
                       criteria), the repo's scripts (the harness: replay.sh); the product repos hold product code only
.claude/agents/        driver.md, orchestrator.md, dev.md, qa.md, reader.md
.claude/skills/        the judgment skills of every track, loaded natively by every run spawned here
harness/goals/*.md  harness/changes/*.md   definitions, committed
evidence/<slug>/       accuracy.md, pr-title.txt, pr-body.md, pr-comment.md, pr-reply-<id>.md, handoff.md, in-game proof
state/hd.db  state/<slug>/*.log  state/briefs/<run>.md  state/wake.orchestrator   (git-ignored)
```

A change definition's front matter: `slug`, `track` (client | fork | central | filestore | harness), `kind` (change |
release), `priority` (P0–P4), `deps`, `goal`, `units`, `feature` (the user's alone: the PR bundle, named as its fork
branch `content/<x>`, `feat/<x>`, `fix/<x>`; none: fork only), `branch`; other keys are the track script's. A package
is no file: `decide.packages` derives one Change per (feature, track with an upstream), slug `pr-<feature>-<track>`,
its `members` the feature's changes on that track in dependency order, its tier their best; `act.changes()` lists both. Definitions are parsed each pass; the ledger holds runtime rows
only. hd.yaml's repos carry `base` (the full ref a candidate starts from; a track with a `deploy` recipe starts it from
its staging, `Track.candidate_base`, and its PR head stays on `base`), `prefix` (dev branches) and `remote` (where
dev refs are pushed; in the product clones `origin` is upstream and `fork` the fork; none: the dev ref stays local).

## 2 Schema (store.py, migration 1)

```sql
PRAGMA journal_mode = WAL;  PRAGMA foreign_keys = ON;  PRAGMA user_version = 1;

CREATE TABLE change_state (                            -- runtime state of a definition
  slug        TEXT PRIMARY KEY,
  closed_at   TEXT, closed_words TEXT,                 -- hd close (the user)
  folded_into TEXT REFERENCES change_state(slug)       -- hd fold (the orchestrator): scope moved, no runs
);

CREATE TABLE run (
  id          INTEGER PRIMARY KEY,
  change      TEXT NOT NULL,
  role        TEXT NOT NULL CHECK (role IN ('dev','qa')),
  mode        TEXT NOT NULL CHECK (mode IN ('code','criteria','judge','plan')),
  input       TEXT NOT NULL,                           -- digest of what the brief holds (head, criteria, answers, verdict)
  brief       TEXT NOT NULL,                           -- state/briefs/<id>.md
  agent_id    TEXT UNIQUE,                             -- bound by the SubagentStart hook
  listed_at   TEXT NOT NULL, started_at TEXT, ended_at TEXT,
  end_kind    TEXT CHECK (end_kind IN ('handback','stop','close','console','handoff','withdrawn')),
  record      TEXT,                                    -- the one hand-back line
  usage_json  TEXT, transcript TEXT
);
CREATE UNIQUE INDEX run_live ON run(change) WHERE ended_at IS NULL;   -- one live run per change

CREATE TABLE session (                                 -- the orchestrator (§13)
  id INTEGER PRIMARY KEY, pid INTEGER NOT NULL, pid_start INTEGER NOT NULL, session_id TEXT UNIQUE,
  definition TEXT NOT NULL,                            -- blob of orchestrator.md + .mcp.json it started on
  started_at TEXT NOT NULL,
  role TEXT NOT NULL DEFAULT 'orchestrator' CHECK (role IN ('orchestrator','driver')),   -- migration 5: the user's chat
  drain_at TEXT, drain_why TEXT,                       -- the hook (context limit) or the pass (definition moved)
  ended_at TEXT, end_kind TEXT CHECK (end_kind IN ('restart','exit','crash')),
  seen_event INTEGER NOT NULL DEFAULT 0                -- the last event id its view printed; 0: no view yet
);
CREATE UNIQUE INDEX session_live ON session(pid) WHERE ended_at IS NULL;

CREATE TABLE submission (
  id INTEGER PRIMARY KEY, change TEXT NOT NULL, head TEXT NOT NULL,
  tree TEXT NOT NULL, tcommit TEXT NOT NULL,
  composite_json TEXT,                                 -- {central: tree, filestore: tree} built in (§11)
  head_tree TEXT,                                      -- migration 9: the head's own tree, which the PR's gate tests (decide.key)
  base TEXT,                                           -- migration 11: the commit the candidate was made on (decide.remake_due)
  run INTEGER REFERENCES run(id), at TEXT NOT NULL,
  UNIQUE (change, head)
);

CREATE TABLE criterion (
  id INTEGER PRIMARY KEY, change TEXT NOT NULL, rid TEXT NOT NULL,
  kind   TEXT NOT NULL CHECK (kind IN ('script','judge')),
  text   TEXT NOT NULL, cmd TEXT,                      -- cmd: a scripted criterion, run by the gate on the candidate
  source TEXT NOT NULL CHECK (source IN ('seed','accuracy','answer','finding','user')),
  source_id INTEGER,                                   -- answer.ask or finding.comment_id
  upstream_only INTEGER NOT NULL DEFAULT 0, waived INTEGER NOT NULL DEFAULT 0,   -- waived: also the seed rows of a line track.md dropped, by a migration
  created_at TEXT NOT NULL,
  UNIQUE (change, rid)
);
CREATE TABLE check_result (                            -- a scripted criterion's result, by built T (decide.built: tree and composite)
  criterion_id INTEGER REFERENCES criterion(id), tree TEXT NOT NULL, ok INTEGER NOT NULL, note TEXT, at TEXT NOT NULL,
  PRIMARY KEY (criterion_id, tree)
);
CREATE TABLE verdict (
  id INTEGER PRIMARY KEY, change TEXT NOT NULL, head TEXT NOT NULL,
  run INTEGER NOT NULL REFERENCES run(id), ok INTEGER NOT NULL,
  criteria_digest TEXT NOT NULL,                       -- sha of the judged criteria (rid, text) it covers
  at TEXT NOT NULL,
  built TEXT                                           -- the T judged (decide.built); current only while the submission builds the same T
);
CREATE TABLE verdict_row (
  verdict INTEGER REFERENCES verdict(id), criterion_id INTEGER REFERENCES criterion(id),
  result TEXT NOT NULL CHECK (result IN ('pass','fail','not-judged')), note TEXT,
  PRIMARY KEY (verdict, criterion_id)
);

CREATE TABLE job (                                     -- one row per (kind, key); ok NULL = in flight or no result
  kind TEXT NOT NULL CHECK (kind IN ('build','gate','deploy','ship','publish','test','measure')),   -- measure: migration 4
  key  TEXT NOT NULL,                                  -- "<tree>:<recipe>"; ship "<branch>:<tcommit>"; publish "<card id>"
  change TEXT, ok INTEGER, detail TEXT,
  pid INTEGER, pid_start INTEGER, scope TEXT, log TEXT,
  started_at TEXT, ended_at TEXT, exit INTEGER,
  PRIMARY KEY (kind, key)
);
CREATE TABLE attempt (                                 -- a start that ended without a result
  id INTEGER PRIMARY KEY, kind TEXT, key TEXT, cause TEXT, exit INTEGER, at TEXT
);
CREATE TABLE step_log (                                -- resumable scripts: up, deploy, ship
  id INTEGER PRIMARY KEY, change TEXT, script TEXT, step TEXT, started_at TEXT, done_at TEXT, detail TEXT
);

CREATE TABLE ask (
  id INTEGER PRIMARY KEY, change TEXT NOT NULL, text TEXT NOT NULL,
  options_json TEXT NOT NULL,                          -- [{"id":"a","text":"…","effect":"dep <slug>"}, …]
  run INTEGER REFERENCES run(id), at TEXT NOT NULL
);
CREATE TABLE answer (
  ask INTEGER PRIMARY KEY REFERENCES ask(id), option TEXT NOT NULL, words TEXT, by TEXT NOT NULL, at TEXT NOT NULL
);

CREATE TABLE card (
  id INTEGER PRIMARY KEY, change TEXT NOT NULL, head TEXT NOT NULL, pr INTEGER,
  steps_json TEXT NOT NULL, texts_json TEXT NOT NULL, digest TEXT NOT NULL, shown_at TEXT,
  UNIQUE (change, head, digest)
);
CREATE TABLE approval (
  card INTEGER PRIMARY KEY REFERENCES card(id), at TEXT NOT NULL,
  spent_at TEXT, spent_why TEXT                        -- published, or a write GitHub refused
);
CREATE TABLE publish_step (
  card INTEGER REFERENCES card(id), n INTEGER, name TEXT NOT NULL, done_at TEXT, result_json TEXT,
  PRIMARY KEY (card, n)
);
CREATE TABLE hold (
  id INTEGER PRIMARY KEY, change TEXT NOT NULL, head TEXT,  -- NULL head: every head
  why TEXT, at TEXT NOT NULL, lifted_at TEXT
);

CREATE TABLE finding (                                 -- a maintainer's word on an upstream PR
  comment_id INTEGER PRIMARY KEY, repo TEXT, pr INTEGER, author TEXT, body TEXT, url TEXT, seen_at TEXT,
  triage TEXT CHECK (triage IN ('finding','ask','ack')), triaged_at TEXT,
  change TEXT, criterion_id INTEGER REFERENCES criterion(id)
);

-- observations
CREATE TABLE ref    (repo TEXT, name TEXT, sha TEXT NOT NULL, seen_at TEXT, tree TEXT, PRIMARY KEY (repo, name));  -- tree: migration 2
CREATE TABLE text   (change TEXT, name TEXT, sha TEXT NOT NULL, body TEXT NOT NULL, at TEXT, PRIMARY KEY (change, name));  -- migration 3: evidence/<slug>/pr-*
CREATE TABLE landed (change TEXT, target TEXT, sha TEXT, at TEXT, PRIMARY KEY (change, target));   -- void once the change has a newer submission (M1): Ledger.landed reads only rows at or after it; a newer head lands again (INSERT OR REPLACE)
CREATE TABLE gh     (url TEXT PRIMARY KEY, etag TEXT, status INTEGER, body TEXT, at TEXT);
CREATE TABLE stack  (change TEXT PRIMARY KEY, script TEXT, containers_json TEXT, desktops_json TEXT,
                     token TEXT, modulus TEXT, started_at TEXT, live INTEGER NOT NULL DEFAULT 0);   -- a change's running server and clients; live (migration 7): a mobile or live-desktop playing on the test server
CREATE TABLE measure (goal TEXT, tree TEXT, value REAL, report TEXT, at TEXT, PRIMARY KEY (goal, tree));

CREATE TABLE event (id INTEGER PRIMARY KEY, at TEXT NOT NULL, kind TEXT NOT NULL, change TEXT, run INTEGER, detail TEXT);
CREATE INDEX event_change ON event(change, id);

CREATE TABLE alert (                                   -- a harness anomaly, one row per subject (§12)
  id INTEGER PRIMARY KEY,
  kind TEXT NOT NULL CHECK (kind IN ('attempts','run-lost','runs-per-head','ask-stale','denied','fault','ci-runner','kpi','pin-conflict','quota','disk')),
  subject TEXT NOT NULL, detail TEXT NOT NULL,
  first_at TEXT NOT NULL, last_at TEXT NOT NULL, count INTEGER NOT NULL DEFAULT 1,
  disposition TEXT CHECK (disposition IN ('filed','dismissed')), change TEXT, why TEXT, by TEXT, at TEXT,
  UNIQUE (kind, subject)
);

CREATE TABLE artifact (                                -- migration 6: a build artifact and its owners (PRD H7)
  kind  TEXT NOT NULL CHECK (kind IN ('image','volume','container','worktree','dir')),
  key   TEXT NOT NULL,    -- the docker name, or an absolute path under a .worktrees/ (a dir: or state/) directory
  owner TEXT NOT NULL,    -- <slug> | <slug>@<T> | job:<kind>:<key> | run:<id>
  at    TEXT NOT NULL,
  PRIMARY KEY (kind, key, owner));
CREATE TABLE disk (path TEXT PRIMARY KEY, free INTEGER NOT NULL, at TEXT NOT NULL);   -- bytes free on a build disk, each pass
```

```mermaid
erDiagram
  CHANGE_DEF ||--o| CHANGE_STATE : "slug"
  CHANGE_DEF ||--o{ RUN : has
  CHANGE_DEF ||--o{ SUBMISSION : has
  CHANGE_DEF ||--o{ CRITERION : has
  CRITERION ||--o{ CHECK_RESULT : "per tree"
  RUN ||--o{ VERDICT : writes
  VERDICT ||--|{ VERDICT_ROW : covers
  CRITERION ||--o{ VERDICT_ROW : judged
  CHANGE_DEF ||--o{ ASK : has
  ASK ||--o| ANSWER : "one"
  ANSWER ||--o{ CRITERION : "source=answer"
  FINDING ||--o| CRITERION : "source=finding"
  CARD ||--o| APPROVAL : "the yes"
  CARD ||--|{ PUBLISH_STEP : "ordered"
  CHANGE_DEF ||--o{ JOB : "by tree"
  JOB ||--o{ ATTEMPT : "no result"
  CHANGE_DEF ||--o{ LANDED : "per target"
  CHANGE_DEF {
    file harness_changes_slug_md
    string track
    string kind "change|release"
    string feature "the user's PR bundle"
    string priority "P0..P4"
    list deps
  }
  CHANGE_DEF }o--o| PACKAGE : "feature, track (derived)"
  PACKAGE }o--|| FEATURE : "one per repo"
  FEATURE ||--o{ CARD : "per (heads, texts)"
```

## 3 The change state machine (decide.py)

```mermaid
stateDiagram-v2
  [*] --> Closed : change_state.closed_at or folded_into
  Done --> Criteria : a section appended (event new 'appended:') after the last submission reopens it
  [*] --> WaitDeps : a dep has no landed row for its target
  WaitDeps --> WaitAsk
  [*] --> WaitAsk : ask without answer
  WaitAsk --> Criteria : a change (not a package) with no run(mode=criteria) recorded "criteria agreed" and no submission, or a section appended since that run (none: since the last submission)
  Criteria --> Dev : qa run handed back "criteria agreed"
  WaitAsk --> Dev
  Dev --> Build : submission(head = dev ref tip), no criterion created and no section appended after it, no failing verdict at head
  Build --> Dev : job(build, candidate).ok = 0
  Build --> Gate : job(build, candidate).ok = 1
  Gate --> Dev : job(gate, candidate).ok = 0 (check_result rows name the failures)
  Gate --> Judge : ok = 1, judged criteria exist and the candidate is made on the current staging (else made again → Build, a conflict → Dev)
  Gate --> Stage : ok = 1 and no judged criteria
  Judge --> Dev : verdict(head, criteria_digest, built).ok = 0
  Dev --> Judge : the same head submitted again after its FAIL (an environment fact fixed), a waiver or a dep landed since the FAIL
  Judge --> Stage : verdict.ok = 1
  state Stage <<fork>>
  Stage --> TestServer : tracks with a deploy recipe and the libraries, head not in ref staging → merge, conflict → Dev
  Stage --> Ship : harness or client, not landed(live branch), every same-track dep in the candidate landed there or closed
  TestServer --> Done : landed(change, staging) and landed(change, live): the test server runs it (or landed on upstream main)
  Ship --> Done : landed(change, live branch): the head there, its verdict ok or its own ship done
  Judge --> Done : a track with an upstream and no staging (nothing to land on, not a library), verdict ok
  Done --> [*]
  Closed --> [*]
```

A package (a Change with `members`) runs its own machine, its dev writing no code of its own:

```mermaid
stateDiagram-v2
  [*] --> Closed : closed, its feature closed, or no open member
  [*] --> WaitMembers : an open member not done, or a member's same-track dep of another feature not merged upstream
  WaitMembers --> Dev : no submission at the package ref, members_digest ≠ the last 'packaged' event, CI failed, verdict FAIL
  Dev --> Build : hd package (members' commits on upstream main or the PR head), push, hd submit (event 'packaged')
  Build --> Gate
  Gate --> Judge : upstream seeds (claims, texts, ci, dupes, style …)
  Judge --> Texts : pr-title/body (new PR), pr-comment, pr-reply-<id> per finding → Dev
  Texts --> Sisters : every sister package of the feature at this point
  Sisters --> Card : no card at the feature's heads, a refusal, or texts moved
  Card --> WaitUser : no approval; a hold on the feature or a standing hold on a package or member hides it
  WaitUser --> Publish : approval row
  Publish --> Published : every publish_step.done_at set
  Publish --> Dev : CI failed at a package head (event on that package; approval kept)
  Published --> Done : landed(package, upstream main)
  Done --> [*]
  Closed --> [*]
```

```python
@dataclass(frozen=True)
class Step:
    kind: str            # done|wait|run|remake|build|gate|merge|card|publish|ship|measure
    why: str             # printed by `hd`; the event detail
    role: str = ""       # dev|qa for kind == run
    mode: str = ""       # code|criteria|judge|plan
    input: str = ""      # digest of the brief's inputs; a run is due while no run exists with this input
    key: str = ""        # the job's key

def next(C: Ctx, ch: Change) -> Step:     # Ctx = (Ledger, Cfg, every definition by slug)
    for guard in GUARDS:                    # ordered; first non-None wins
        if step := guard(C, ch): return step
    return DONE

GUARDS = [
    closed,            # change_state.closed_at or folded_into → done; landed where done → done unless a section was appended after the last submission (reopened)
    deps_live,         # a dep with no submission (not landed, not closed) → wait; a submitted same-track dep joins the candidate with its own, transitively (decide.candidate_deps), unless its head is in its base already (a fork-only dep done on staging always joins); its landing is waited for by ship_due, stage_due or, for a package, members_wait;
                       # a dep on another track (a harness fix, a library) must land or close; a server dep on another track (a change
                       # off the server tracks: any, a library included; else a staged one) must be live with its own server deps, transitively (landed 'live': the test
                       # server runs it, the only server a mobile reaches), its PR held in the outbound queue or not
    ask_open,          # an ask with no answer → wait (the question)
    criteria_due,      # every track, not a package: no run(mode=criteria) with record "criteria agreed" and no submission → run qa/criteria (one criterion per
                       # definition section); a section appended since that run's listing (none agreed: since the last submission) → run qa/criteria again, its input the appended event ids
    dev_due,           # no submission at the dev ref's tip, or a criterion created or a section appended after it, or a failing verdict at head,
                       # or a build/gate/ship job ok 0 at the candidate failed twice alike, or a merge conflict at the staging tip / CI failure / missing text
                       # → run dev/code; a first build/gate/ship failure → rerun (store.rerun: the same key once more, event 'rerun' keeps
                       # the first detail); a second unlike the first (a gate: other failing rids, those waived since left out of both) is outside the head → alert (fault, once), no dev; the input digests the tip, the reasons, the answers since the submission and the
                       # deps that have landed, for a change off the server tracks its server deps live (a blocker filed by the dev lands → the dev runs again); a FAIL verdict over another criteria set (a waiver since), older than a dep's landing or older than its head's submission (hd submit of the same head again: the dev fixed an environment fact it failed on, e.g. a tag published with track.sh rsprot) goes to judge_due first (outdated);
                       # a FAIL as the only reason while a dep not done has a submission newer than the change's (its head not in the judged candidate) → wait for its landing; an event 'candidate-conflict' at the tip since the submission (the remake) → run dev/code
    remake_due,        # a dep landed (any target) after the submission and after the last 'remade'/'candidate-conflict' event → remake (act.remake:
                       # hd.make_candidate on the current candidate base and deps; another tree replaces the submission's candidate, which is built,
                       # gated and judged; the same tree stands; event 'remade', or 'candidate-conflict' on a conflict); a judge due (judge_due) on a
                       # candidate whose base is not the current staging (submission.base) → remake too: a judge only ever runs on staging as it is
    build_due,         # tracks whose recipe has build: job(build, key) missing → build; running → wait; 3 attempts → wait
    gate_due,          # job(gate, key) missing → gate; running → wait; 3 starts without a result → wait (alert)
    judge_due,         # judged criteria and no verdict(head, digest), or its FAIL outdated or not current (built moved) → run qa/judge, a re-judge's input carrying
                       # the stale verdict's id; the re-judge's own verdict is newer than every submission, dep landing and waiver before it, so a FAIL again is dev_due's
    stage_due,         # tracks with a deploy recipe and the libraries (central, filestore: their own staging): no landed(change, staging) → merge (act.stage) once every staged dep is on staging (staging runs the head, not its candidate); a recorded conflict is dev_due's
    live_wait,         # on staging, no landed(change, live) → wait for the deploy (a change is done once the test server runs it)
    ship_due,          # harness/client: not landed(base) → ship (one job(ship) in flight per branch) once every same-track dep in the candidate (decide.candidate_deps) has landed(base) or closed, else wait; shipped → wait landed
]
PACKAGE_GUARDS = [     # a Change with members (decide.packages): the feature's PR on one repo
    closed,            # closed, its feature closed, every member closed, or landed(upstream main)
    members_wait,      # an open member not done → wait; a member's same-track dep of no feature or of another feature not merged upstream → wait (G4)
    ask_open,
    dev_due,           # as above, plus members_digest(open members, their tips) ≠ the last 'packaged' event (hd submit writes it): the dev
                       # runs hd package, pushes, submits; a CI failure or FAIL verdict is fixed in a member it files (hd new --feature)
    build_due, gate_due, judge_due,   # its candidate is the package itself on base (Track.candidate_base(ch)), never staging
    texts_due,         # text rows missing: title and body (no PR on the feature's branch yet), the comment, a reply per finding → run dev
    sisters_wait,      # a sister package (same feature, another repo) not yet at this point → wait
    feature_card,      # on the feature's first open package: no card at card_head (its head, or a digest of the sisters' heads) unless a
                       # published card's PRs already sit at those heads (a sister merged), a refusal, texts moved → card; no approval → wait
                       # the user (held by a hold on the feature or a standing hold on a package or member); approved, steps undone → publish
    published_wait,    # not landed(upstream main) → wait (maintainers)
]
GOAL_GUARDS = [
    measure_due,       # a goal whose target tree moved since measure.tree → measure
    archive_due,       # an official goal's build not archived → measure job <build>:archive (tracks/client/official.py); failed → alert
    plan_due,          # a goal below target with no open change naming it → run dev/plan on its track
]

def plan(L: Ledger, changes: list[Change], cfg: Cfg) -> list[Action]:
    """next() per open change and package in priority order (harness, then packages, then new content; each at the best
    tier of the changes it blocks; below cfg.hold skipped). A run Step is listed only while live runs < cfg.agents
    and no run with that input parks it (one that ended by hand-back, or a listing stopped before it started, does: a new
    fact makes a new input; one that died with its console, handed off, was stopped once started or was withdrawn gets a successor); a listing not yet
    started whose change no longer plans a run (it now waits on a dep, a job or the user) is withdrawn, its slot freed; a job Step only while no job of its key (a ship: of its branch) is in flight; a card
    only when not shown at its digest. A harness change is P1 at least. Besides the changes, one deploy per staging
    tree of each server track whose script has a deploy recipe (Action change "<track>:staging"), waiting while a stack
    row marked live has a live run or job (Ledger.live_users: a deploy recreates the stack under it); a failed one is an
    alert (key "deploy:<key>"), never started again under that key. Below hd.yaml
    `free` on a disk row, a build or gate waits and no deploy is listed. Last, one release per artifact none of whose
    owners is live (Action change "release", key "<kind>:<key>"): owner_live() holds for a job running, a run not
    ended, an open change not done (<slug>), and for <slug>@<T> while a job of T runs, a run of the change is live, or
    T is the built tree of its current head or of its latest card's head; staging@<T> while staging's tree is T less its composite suffix.
    A change closed, merged (done) or withdrawn (its definition gone) owns nothing."""
```

## 4 The pass (`hd tick`: a 60 s timer, after every run end, after every command)

```mermaid
flowchart TD
  T0([timer / run end / command]) --> F
  subgraph OBS["observe.py"]
    F["git fetch each repo with an open change<br/>for-each-ref → UPSERT ref where sha changed"] --> LA["for each target and each open change with no landed row since its last submission:<br/>merge-base --is-ancestor head target → landed (replacing a row older than the last submission)"]
    LA --> P["jobs with a pid and no ended_at:<br/>pid gone → exit, log tail → attempt or ok<br/>sessions: pid gone → crash, started runs → console; definition moved → drain"]
    P --> GH["disk rows: free space of ~/src and /mnt/c<br/>packages: evidence/<slug>/pr-* → text rows;<br/>the PR on the feature's branch: GET If-None-Match → gh row (free while unchanged);<br/>comments by others → finding rows; merged_at → landed on upstream main<br/>an official goal: the build its Google Play page names (once per clock hour) against the client's release tags → measure row"]
  end
  GH --> D["decide.plan over the parsed definitions and the Ledger"]
  subgraph ACT["act.py"]
    D --> S["start jobs in systemd scopes → INSERT job"]
    D --> B["write a brief per new run Step → INSERT run"]
    D --> M["merge gated server heads into staging"]
    D --> R["release each artifact no live owner names<br/>(the verb, then its absence observed → DELETE artifact)"]
    D --> E["INSERT event where the Step differs from the change's last;<br/>UPSERT alert rows from the anomaly queries"]
    E --> W["rewrite state/wake.orchestrator when a spawn, ended, drain, decide or alert line is new"]
  end
```
Writes happen in short transactions inside act. A pass that raises (a definition it cannot read, an act that fails)
records a `fault` alert (`pass`, `act:<slug>`) and goes on: the pass never dies silently. A second tick while one runs exits at once (`flock state/tick.lock`);
a dry run takes no lock. `hd tick --dry-run --db <copy> --offline` runs decide over a copy with observe skipped: the
replay check (§9). Every writing command and every run end starts a pass without waiting for it (`act.tick_later`).

## 5 observe.py

```python
def fetch(db, T) -> set[str]:           # git fetch --all --prune; for-each-ref → UPSERT ref; returns names whose sha changed
def landed(db, T, changes):             # every pass, each target (moved or not): merge-base --is-ancestor per open change with no landed row since its last submission → INSERT landed;
                                        # a track without upstream: only a head whose last verdict is ok or, with none, whose own job(ship) is ok (another change's ship can carry an unchecked head there)
def procs(db):                          # a job whose (pid, pid_start) is gone: a result recorded → ended_at; else ended_at,
                                        # pid NULL and an attempt row (the log's last line, hex runs dropped) so the pass
                                        # starts it again, up to three attempts (alert 'attempts')
def runs(db)                            # a live run whose transcript ends with its agent's interruption → ended console (nothing else fires)
def sessions(db, definition):           # a live session whose pid is gone → crash, its started runs → console; a live
                                        # session whose definition digest differs from HEAD's → drain_at
def texts(db, slug)                     # evidence/<slug>/pr-title.txt, pr-body.md, pr-comment.md, pr-reply-<id>.md → text rows by sha
def transport(method, url, data, headers)  # one `gh api -i` call → (status, headers, body); tests replace it
def gh(db, url) -> dict | list | None:  # GET with If-None-Match from the stored ETag; 304 → stored body (no quota);
                                        # 200 → UPSERT; quota or the login refused → alert('quota'); None when unknown (the step holds)
def pr(db, T, P, ours)                  # a package's PR, found by its feature's branch (pulls?head=AlexPerrin:<feature>, Ledger.pr_on_branch:
                                        # the open one, else the latest); its gh row (Ledger.pr reads state, draft, head, title, body, merged_at); issue and
                                        # review comments not by a bot or us → INSERT OR IGNORE finding (+ a triage event);
                                        # merged_at → landed(package, upstream main) (a squash or rebase merge is seen only here)
def official(db, g, T)                  # the official OSRS Android build its Google Play page names (play_page(), tests replace it; read once
                                        # per clock hour into a gh row: Play sends no validator; unreachable → the last stands, no version →
                                        # alert('fault', 'official')) against the newest client tag <build>-v<ours> → measure(g, tree=build, 100|0)
def checks(db, upstream, sha) -> list   # the latest check run per name at sha plus commit statuses; None when unknown
def stacks(db, tracks)                  # a stack row (mirrored from up.json by `hd stack`) with no live run → `track.sh down`
                                        # in the scope hd-down-<slug>, once at a time: a run's end releases its containers
def disk(db, free_gb)                   # statvfs of ~/src and /mnt/c → disk rows; below hd.yaml `free` → alert('disk')
                                        # naming the compaction (wsl --shutdown, Optimize-VHD -Mode Full: the user's)
def mcp(db)                             # osrs-mcp containers above their live clients (label osrs-mcp.client: the session's pid,
                                        # one per session: mcp/osrs-mcp.sh removes its predecessors and ends with its client's stdin,
                                        # its keeper removing the container once made, however early the end) → alert('fault')
def alerts(db)                          # UPSERT alert rows from the anomaly queries (§12); dedup on (kind, subject)
```
GitHub is read each pass only for open packages, conditionally (a 304 costs no quota); checks only by a publish.

## 6 act.py: candidates, keys, jobs, staging, briefs

```python
def candidate(repo, base, heads) -> (tree, tcommit):
    """Fold `git merge-tree --write-tree` over base (Track.candidate_base: staging on a track with a deploy recipe, so the
    fork's judge proves the change with the token login and pins the test server runs, else hd.yaml's base), each
    dependency head not yet in it nor in a later head (closure, deps first) and the head; then
    `git commit-tree` with GIT_COMMITTER_DATE = the newest parent's date, so the same inputs give the same commit
    and the fork CI's child commit keeps its result. A conflict raises Conflict(files): the dev's step.
    A Central or FileStore dependency adds no commit: its candidate is built in (§11) and
    joins the key as _c<tree12> / _f<tree12> (decide.built: the T of the jobs and the image or:<T>)."""

def key(C, ch, kind, submission) -> str:
    """f"{tree}:{recipe}", recipe = the version `tracks/<repo>/track.sh recipe` prints for that verb (one line per verb:
    `gate harness-1`), read once per pass into Track.recipes; a dev bumps it when the verb's output changes. A gate's
    tree carries _h<head_tree12> where the head's tree is not the candidate's: the gate tests the PR (the head on base,
    CI and spotless) too, so a new head whose staging candidate is the same tree is gated again, its build reused. The fork's
    deploy version carries the digest of the files the live stack runs from this checkout (the compose, switch.env,
    the jav_config template), of the scripts that build its image (build/build.sh, its init scripts, the FileStore
    track.sh its composite publishes through) and of the sign-in's secret and certificate it bakes from state/live/token, so a shipped
    or moved one deploys. A track without a `build` line has no build step. A fixed checker
    re-runs by `hd regate`, never by a moved key."""

def start(db, step, ch, T):
    """systemd-run --user --scope --unit hd-<slug>-<kind>-<key12> -- tracks/<repo>/track.sh <verb> <slug> <key>, with
    HD_ROOT, HD_DB, HD_SLUG, HD_KEY, HD_TREE, HD_TCOMMIT, HD_HEAD, HD_BASE, HD_REPO, HD_CLONE, HD_LOG, HD_RC in its
    environment, over the host's own names alone (observe.host_env: a pass started by a job's end holds that job's); INSERT job(kind, key, change, pid, pid_start, scope, log). The script's last act is `hd job <kind>
    <key> ok|fail <detail>` (<key> is HD_KEY as given, a failed build in a gate included; a gate: `hd gate <slug> <key> <dir>`, which runs every scripted criterion in the
    candidate's files and records a check_result per criterion); the wrapper writes its exit to
    state/<slug>/<kind>-<key12>.rc. Builds take one of hd.yaml `builds` slots (flock on ~/.cache/hd/build.<i>.lock, machine-wide as the gradle-<i> volume is)."""

def clone(T, ch) -> path:
    """<repo>/.worktrees/<slug> on the dev branch, created from base when missing (the brief names it)."""

def follow(db, T, slug="") -> wt:
    """In <repo>/.worktrees/staging (created once from the base): every pin of hd.yaml whose fork tip staging lacks is
    merged in order, event('pinned'), unless reverted out; a `local/*` pin hd.yaml no longer lists, and the pin
    `{branch: slug}` that change supersedes, is reverted (git revert -m 1), event('unpinned'); a pin that does not merge or
    revert → alert('pin-conflict') and None. Each pass runs it after the fetch (follow_pins, pushing fork staging when it
    moved), so a moved pin reaches staging, every candidate and the deploy without a head."""

def stage(db, ch, T, head):
    """follow(db, T, ch.slug), then git merge --no-ff <head>, push fork staging, event('merged'); a conflict →
    merge --abort and event('merge-conflict', '<head7> <staging7> <files>'), which dev_due reads while staging is still at
    that tip (a moved staging is merged again first). The pass then lists one deploy
    job per staging tree (`track.sh deploy`, keyed `<staging T>:<recipe>`: the fork's staging tree with the libraries' staging trees as its composite suffix, store.staging_composite), which the deploy script refuses without the
    live key pair in state/live/key or a jav_config naming a foreign host, both before any live container
    is recreated; every failed exit records the job failed, so a failed deploy is never started again under the runs on
    the live stack (only a killed one is). A closed change: git revert -m 1 of its merge commit."""

def brief(db, ch, step) -> path:
    """state/briefs/<run id>.md: the definition; the criteria with their latest results and verdict marks; answers
    and findings since the last submission; job details and log paths; the files the dev branch touches against base
    (git diff --stat); the previous run's record and the failures after it; the hand-off file if any; clone, build copy
    and evidence paths; the exact hand-back line expected."""

def wake(db):
    """Rewrite state/wake.orchestrator with the lines new since the last wake; unchanged → no write."""

def release(db, kind, key) -> bool:
    """The verb of an artifact no live owner names: docker rmi | docker volume rm | docker rm -f; git worktree remove
    --force (then rm -rf, worktree prune); rm -rf. Idempotent; the artifact's rows go only once `docker <kind> inspect`
    answers "no such" or the path is gone, else alert('fault', 'release:<kind>:<key>') and the next pass tries again."""
```
Artifact rows are written where the artifact is made: the clone by `brief` and `job_env` (owner the change), every other
by the track script through `hd own` before it makes it: `or:<T>`, `osrs-openrune:<T>` and the rollback tag
(`<slug>@<T>`, `staging@<T>`), the build copy and the Central and FileStore copies (the change), the cache store
`or-cache-store-<revision>` (`<slug>@<T>`), `build-<slug>` and `boot-<T>` (the job), a harness or lab candidate dir
(the job). The image context is removed as soon as its image is built, the build cache (`docker builder prune`) when
no `build-*` container is live, and every Gradle run mounts the home of its build slot, `gradle-<slot>`: bounded by `builds`, shared across slugs, one writer
each (Gradle's file locks do not reach across containers).
Staging is created once from upstream/main; each pass and each merge it follows hd.yaml's pins: a pin whose fork tip staging
lacks (new, or moved by the user) is merged in order; a pin leaves it only by a revert, and stays out: before the head of
the change that supersedes it merges, or, a `local/*` pin hd.yaml no longer lists, at the next pass. The pins are what the test server needs beyond upstream's release bundle; a change's tree
is upstream main's, so a pin never serves a change's build or tests:
- `local/android`: the official Android client (ENHANCED_ANDROID) logs in and plays; upstream serves desktop only.
- `local/test-commands`: the testers' commands on the test server (stacked on `local/android`).
- `local/world-settings`: test-server world settings no `game.yml` key gives: every account a member, a new character
  in Lumbridge, 1x XP whatever the realm, the clan tabs' no-clan state.
- `local/skip-cs2-packs`: custom clientscripts numbered right after the stock range; the official Android client
  crashes at cache sync on groups far above it (upstream numbers its own from 45553).
A ship (harness, client): `track.sh ship` recomputes the candidate on the live tip (`hd candidate`); a tree other
than the gated one is gated there and then; the live branch fast-forwards to it and is pushed. A head that no longer
merges records `ship fail`, the dev's step. The harness ship and `hd commit` both hold `state/ship.lock`: no commit moves
the live tip between a ship's candidate and its push (the engineer's commits go through `hd commit`).

## 7 publish.py: the card and the publish

```python
def card(db, feature, pkgs, tracks, head) -> card id:
    """One card per feature (card.change = the feature, card.head = card_head), each step naming its package and track:
    per package push (unless its PR is at its head; to the fork branch named by the feature, never forced) → pr (open a
    draft) | edit (a title or body that differs) → ci (if pushed, new or draft); then per package comment (pr-comment.md,
    then each pr-reply-<id>.md whose comment is newer than our latest comment on the PR: an answered finding gets no
    second reply, publish.answered) → ready (if new or draft), so every sister PR is open and green before any is
    readied. A release: build-asset → notes → publish. texts: {package: {title, body, comment}}; digest = sha256(steps +
    texts). INSERT OR IGNORE card; INSERT publish_step rows with done_at NULL; event('card', the rendered card)."""

def approve(db, feature, head):
    """The user's approval: refuses unless the feature's latest card is at head, not held, not yet approved;
    INSERT approval."""

def publish(db, card_id, tracks):
    """hd publish (a job of kind publish, key = the card id): each publish_step with done_at NULL, in order, on its
    step's repo, executed with the card's texts, never anything re-read from the PR or evidence/; success → done_at,
    result_json (a PR it opened is read back from there on a resume). ci: observe.checks() until every check at head
    concluded; a failure → event('ci-failed') on that package, approval kept, stop (the package dev's step). A GitHub write refused → approval.spent_why, stop (a new card names it). A read unknown
    (quota) → stop with no step done; the pass starts it again. After the last step: approval.spent_why = 'published'."""
```

```mermaid
sequenceDiagram
  participant U as User
  participant O as Orchestrator
  participant P as hd tick
  participant C as hd publish
  participant GH as GitHub
  P->>P: feature_card → INSERT card, publish_step×5
  P->>O: wake: card content/genie @306d7ed
  O->>U: the card in full
  U->>P: ! hd approve content/genie 306d7ed → INSERT approval
  P->>C: publish_due → job(publish)
  C->>GH: step 1 push
  C->>C: publish_step 1 done_at
  C->>GH: step 2 PATCH title/body (card texts)
  C->>C: publish_step 2 done_at
  Note over C: process killed
  P->>P: procs(): pid gone → attempt, publish_due still true
  P->>C: job(publish) again
  C->>C: steps 1, 2 done → skipped
  C->>GH: step 3 checks at 306d7ed … green
  C->>GH: step 4 POST comment (card text)
  C->>GH: step 5 ready
  C->>C: approval.spent_why = 'published'
```

## 8 Commands (hd.py)

| command | caller | writes |
|---|---|---|
| `hd` | orchestrator, driver (refused to an agent, §12) | a pass, then the session's view, only lines newer than its `seen_event` (a session's first view: than its role's last, plus what is still open, §13): the orchestrator's `drain` or `spawn` (`Agent(dev, "Read and follow state/briefs/17.md")`), `ended`, runs (each live run's line, under it its unfinished agents and background shell tasks: id, started, last moved, transcript or output, read from Claude Code's `subagents/*.meta.json` and the run's transcript), `landed`, `alert`, `decide`; the driver's `card`, `question`, `decide`, `triage`, runs, goals |
| `hd tick [--dry-run] [--db F] [--offline] [--defs D]` | timer, hook (an agent: `--dry-run` only, §12) | the pass; `--dry-run` prints plan() and writes nothing; `--defs` reads another tree's `changes/` and `goals/` (the replay, the fixtures) |
| `hd new <slug> --track --title --body [--deps] [--blocks <c>] [--on <c>] [--feature <f>] [--goal] [--units] [--from-alert <id>]` | orchestrator, dev, user | harness/changes/<slug>.md; `--on` appends to an open change (with `--blocks`, that change blocks the named ones); `--feature` only for a fix of a feature's PR (a package's dev, a finding) or the user's word; `--from-alert` carries the alert's evidence |
| `hd fold <a> --into <b>` | orchestrator | change_state.folded_into; a's text appended to b |
| `hd show <slug>` | runs, orchestrator | nothing: prints the brief text |
| `hd criterion add <slug> <rid> --kind script\|judge --text [--cmd] --source [--source-id]` | qa (criteria), the pass (seeds, findings) | criterion (an existing rid corrected in place, its check results dropped) |
| `hd package <slug>` | a package's dev | nothing in the ledger: in the package's clone, resets to the feature's published branch (or upstream main) unless the branch already descends from it, then cherry-picks every member commit (`rev-list --no-merges` of the member's head, not on base nor a pin) the branch lacks by author, author date and subject, members in dependency order; a conflict stops for the dev |
| `hd submit <slug>` | dev | submission(head, candidate): the dev ref's tip is done; a package's also writes event('packaged', members_digest); refuses an unpushed ref (product tracks) or a conflicting candidate; the same head with a new candidate (a dep's head moved, its library composite changed) replaces it; refuses a head its replay failed while evidence/<slug>/replay.md is absent (§9); the same head and candidate after a failed gate clears that gate (store.regate_failed: the fix was outside the tree, e.g. replay.md), so it runs again; prints the hand-back line |
| `hd verdict <slug> <head> <verdict.json>` | qa | verdict, verdict_row; refuses a missing criterion, `pass` on an unchecked one, no live qa run |
| `hd ask <slug> <text> --option id:text:effect… [--recommend <id>]` | runs | ask (one open per change); a recommended option with an internal effect (dep, waive, close, move-repo) is a `decide` line to the orchestrator and the driver (whoever answers first), every other ask a `question` to the driver |
| `hd answer <slug> <option>[,<option>…] [words]` | driver (the user's words); orchestrator (only the recommended option of a `decide` line; answer.by) | answer, and each chosen option's effect in the same transaction: dep (definition edit), waive (criterion.waived; a gate that failed is read without it: `Ledger.job`), accept-difference (criterion source=user), reply <comment id> (the words → pr-reply-<id>.md; a bare reply records the words only), feature <branch> [slug…] (the user bundles: sets `feature:` on the asked change or the named ones), move-repo, user-act <act> (an act only the user may take, such as a push to a ref other than the run's dev ref: the user takes it, the answer records it), close (closes the change as the user's own close does) |
| `hd triage <comment_id> finding\|ask\|ack` | orchestrator | finding.triage; finding → a new change `<track>-<pr>-c<id>` of the PR's feature with the judged criterion `finding-<id>` (skill pr-text); the finding stays the package's, whose dev writes its reply; ask → an ask on the package whose option `r` (effect `reply <id>`) makes the user's words `pr-reply-<id>.md` |
| `hd hold <slug or feature> [--all] [--lift] [why]` | orchestrator | hold: on a feature it hides the feature's card; a standing hold (`--all`) on a member or package hides it too |
| `hd approve <feature> <head>`, `hd close <slug or feature> <words>` | **the user only** (a `!` command, or the user's "approve" / "close" in a remote session's chat, run by the driver; the hook denies runs) | approval of the feature's card; change_state.closed_at (a closed feature closes its packages) |
| `hd publish <card id>` | the pass (a job) | publish_step, approval.spent, job(publish) |
| `hd stack <slug> <up.json>\|--clear` | track scripts (`up`, `down`, `live-desktop`) | the stack row: the change's running containers, desktops, token, modulus, live; a live row is written under state/tick.lock, between passes, and its up then waits on state/live/stack.lock shared, which act.start holds for a deploy from inside its pass to the deploy's exit |
| `hd own <kind> <key> <owner>` | track scripts | artifact: refuses a path outside a .worktrees/ or state/ directory |
| `hd job <kind> <key> ok\|fail [detail]`, `hd step <slug> <script> <step> start\|done` | track scripts | job; step_log; a deploy ok marks every change then on staging landed `live`, and each library change whose head is in the library head it built in |
| `hd gate <slug> <key> <dir>` | track scripts (`track.sh gate`, a ship on a new tree) | check_result per scripted criterion at the key's built T (tree and composite), then job(gate); a candidate on staging also gives its criteria `PR_TCOMMIT`, the head on base with each same-track dep that merges there (a dep that conflicts with base serves staging alone and is left out; unset when the head itself conflicts, its package's step), the tree `spotless` checks |
| `hd candidate <slug> [--base sha] [--head sha] [--composite]` | track scripts (`track.sh ship`, the builds), anyone | nothing: prints `<tree> <tcommit>` of the head on base (default the candidate base) with its same-track deps not yet in it, as `hd submit` builds it; `--composite`: `CENTRAL=<clone>:<head>` / `FILESTORE=…` lines, the libraries it builds in (on staging: `staging_composite` with each dep head not yet in a library's merged onto it), as `submission.composite_json` records them |
| `hd fault <run> <what>` | any run | alert(kind='fault') |
| `hd dismiss <alert id> <why>` | orchestrator | alert.disposition |
| `hd stop <run>` | orchestrator | run.ended_at, end_kind=stop; `systemctl --user stop hd-<run>.slice` |
| `hd scope <run>` | the hook, before every Bash command of a run | moves the calling shell into `hd-run-<id>.scope` (created with a placeholder sleep); silent when the user manager refuses |
| `hd regate <slug>` | driver, a harness dev | makes the last submission's candidate again on the current candidate base and deps: a base moved since (a fix landed) records the new candidate, which the pass builds and gates; else deletes job(build), job(gate) and check_result at that tree: a fixed tool re-runs them at the same tree; a goal: its failed measure jobs; `staging`: the failed deploy |
| `hd kpi` | anyone | nothing: the harness goal's metrics |
| `hd commit <paths> -m` | orchestrator | a pathspec commit as Alex Perrin with the co-author line; pushes the live branch |
| `hd restart` | orchestrator, once `hd` prints `drain` and no run of it is live | session.ended_at, end_kind=restart; exits the claude process |
| `hd session-ended` | orchestrator.sh | ends a dead session; exit 1 when the last session ended by the user's exit |

Sample view:
```
spawn    Agent(dev, "Read and follow state/briefs/212.md")   pr-content-genie-fork  P2  dev: CI failed at 306d7ed (Formatting)
spawn    Agent(qa,  "Read and follow state/briefs/213.md")   cannon-354 P2  judge: 11 criteria at 8c6d967
card     feat/friends @3f9a0c2  OpenRune/OpenRune-Central-Server (new PR), OpenRune/OpenRune-Server#470
           1 OpenRune/OpenRune-Central-Server: push 1c2d3e4 → fork feat/friends
           2 OpenRune/OpenRune-Central-Server: open draft PR feat/friends → main   ── title ──  <title>  ── body ──  <full body>
           3 OpenRune/OpenRune-Central-Server: CI at 1c2d3e4
           4 OpenRune/OpenRune-Server: push def7f2c → fork feat/friends
           5 OpenRune/OpenRune-Server: CI at def7f2c
           6 OpenRune/OpenRune-Central-Server: comment   ── text ──  <push summary>
           7 OpenRune/OpenRune-Central-Server: ready for review
           8 OpenRune/OpenRune-Server: comment   ── text ──  <push summary> <reply to #r1734 quoting it, @maintainer>
           pr-feat-friends-central: verdict PASS (run 201)   evidence/pr-feat-friends-central/
           pr-feat-friends-fork: verdict PASS (run 203)   evidence/pr-feat-friends-fork/
           yes: ! python3 harness/hd.py approve feat/friends 3f9a0c2   no: hd hold feat/friends "<why>"   close: ! … close feat/friends "<why>"
question hunter-408  "dupes-3 needs the shop sell path: (a) dep server-shop-sell  (b) waive dupes-3  (c) accept-difference 'shop sell out of scope'"
triage   #448 comment 2201 by <maintainer>: "Could you also update the FileStore side?"
alert    attempts build:9ac1…:r3 ×3 "cannot allocate memory" state/genie-355/build-9ac1.log   → hd new --from-alert 7 | hd dismiss 7 "<why>"
runs     7/7 live: 210 dev genie-355 (41 turns) …
live     genie-355                run 210 dev agent a1f…: last moved 2 min ago, …/subagents/agent-a1f….jsonl
  agent  a7c…: started 2026-11-12T14:02:11Z, last moved 0 min ago, …/subagents/agent-a7c….jsonl
  shell  b8a1ri007: started 2026-11-12T14:05:40Z, last moved 1 min ago, /tmp/claude-1000/…/tasks/b8a1ri007.output
goals    client-api 71% @4f0c…   server-content 38% @staging 9ac1…
```

## 9 Harness changes: the replay check

```mermaid
flowchart LR
  D["dev run in .worktrees/slug on branch harness/slug"] --> H["hd submit"]
  H --> G["gate on the candidate = merge-tree(live tip, head)"]
  subgraph GR["scripted criteria"]
    G --> T1["tests: unittest on the candidate"]
    G --> T2["replay: sqlite3 .backup of state/hd.db at rest,<br/>definitions and HD_ROOT frozen;<br/>candidate hd tick --dry-run --db snap --offline<br/>versus its merge base's hd; diff -u"]
  end
  T2 --> J{"diff empty, or explained by<br/>evidence/slug/replay.md"}
  J -- no --> DEV["the dev's step: replay.md or a new head<br/>(hd submit refuses the same head)"]
  J -- yes --> S["ship: fast-forward the live branch"]
```
The harness track's seed criteria are `tests`, `replay` (`tracks/harness/replay.sh`, run with the candidate's files as
cwd: the candidate's plan against its merge base's, both over the live definitions (`--defs`), so only the change's own
effect shows), `fork-tools` and `client-tools` (the track scripts' suites, which keep only the host's own environment names: no caller's `HD_*`, composite or port reaches a script). A candidate that must plan differently
writes `evidence/<slug>/replay.md`, read from the live checkout, saying what differs and why.

The replay is a function of the snapshot and the code alone, so the same candidate and base give the same answer at
every gate (`tests/test_replay.py` replays twice on one snapshot and compares). Everything both passes read is frozen
once in a work dir before either runs: the ledger is one `.backup` brought to rest (every live run ended as `console`,
which parks nothing; every job in flight, every live stack mark and every disk row gone: the moment's rows that turn a
planned step into a wait or nothing while they last, e.g. a deploy in flight hiding a deploy key the candidate moves),
then copied once per side, so neither pass sees the other's seeds or migrations; `harness/changes` and `harness/goals`
of the live checkout are copied once (they move while a gate runs); `HD_ROOT` is a frozen root holding a copy of
`state/live/token` (the fork's deploy recipe digests it). `decide` reads no clock and runs no subprocess; `act.cfg`'s
`track.sh recipe` reads only the tree's files and that frozen root. On a difference the gate log shows the unified diff
of the two plans (`--- base <mb>` / `+++ candidate`). Since a replay repeats, `hd submit` refuses a head whose replay
failed (`store.replay_unexplained`: a failed `replay` check result at its submitted tree) while
`evidence/<slug>/replay.md` is absent: the dev explains the difference or changes the head. A dev's out-of-scope limit is `hd new … --blocks <own slug>`; a duplicate is folded by the orchestrator.

## 10 Tests

```
tests/fixtures/ledger-<n>.db   snapshots of the live ledger at known moments (sqlite3 .backup); defs-<n>/ the definitions then
tests/fixtures/ledger-<n>.plan the plan over that ledger with those definitions (`hd tick --dry-run --offline --db --defs`)
tests/test_decide.py           one class per PRD group (T, G, H, A): a hand-built ledger, one inserted row moves one Step;
                               snapshots of the live ledger join as fixtures once it holds every kind of row
tests/test_store.py            every migration upgrades every older fixture; CHECK, FK and UNIQUE violations refused
tests/test_observe.py          fetch, landed, candidate (linear, merged, conflicting), procs over a throwaway git repo
tests/test_publish.py          publish() over a fake GitHub transport: killed after step n → resumes at n+1 with the card's texts
tests/test_act.py             the pass acts on every Step kind it lists (a brief, a job start, a merge, a card) over a temporary ledger
tests/test_hook.py             the hook's JSON in and out: bind, the denials, a run's directory and devices, the scope line, the hand-back and its refusal
```
decide.py takes a Ledger and never runs a subprocess, so it is tested over real snapshots, not fakes.

## 11 Tracks and repos

| hd.yaml key | upstream | base → head | delivers |
|---|---|---|---|
| `client` AlexPerrin/osrs-plugins-reverse | — | `main` → `client/<slug>` | RuneLite plugins in the official Android app; APK releases |
| `fork` AlexPerrin/OpenRune-Server | OpenRune/OpenRune-Server | upstream `main` → `dev/<slug>` | game content and behaviour; the test server |
| `central` AlexPerrin/OpenRune-Central-Server | OpenRune/OpenRune-Central-Server | upstream `main` → `dev/<slug>` | accounts, sessions, world-link auth, `jav_config.ws`, `worldslist.ws` |
| `filestore` AlexPerrin/OpenRune-FileStore | OpenRune/OpenRune-FileStore | upstream `main` → `dev/<slug>` | the cache library: I/O, every config codec, gameval references, packing |
| `harness` AlexPerrin/RuneHarness | — | live branch → `harness/<slug>` | this repo |
| `lab` AlexPerrin/pr-lab | itself | `main` → `dev/<slug>` | the PR lab: a repo of our own as its own upstream, so every GitHub path of the loop (a PR, CI, comments, a merge landing) runs without a maintainer; its CI fails on a root file named `FAIL` |

```mermaid
flowchart LR
  subgraph libs["published libraries (Maven dev.or2)"]
    FS["filestore"]
    CE["central-common, central-worldlink"]
  end
  FORK["OpenRune-Server<br/>gradle/libs.versions.toml"] -->|"or2 = x.y.z"| FS
  FORK -->|"openruneCentral = x.y.z"| CE
  FSD["filestore change dev/slug"] -. "published Maven directory: dev.or2:* resolved from it alone" .-> FORK
  CED["central change dev/slug"] -. "composite build: openrune.central.includeBuild" .-> FORK
  FSD -->|"PR after the yes"| FSU["OpenRune/OpenRune-FileStore main → release"]
  CED -->|"PR after the yes"| CEU["OpenRune/OpenRune-Central-Server main → release"]
  FSU -->|"a server change bumps the version"| FORK
  CEU -->|"a server change bumps the version"| FORK
```

- The fork consumes Central and FileStore as published Maven artefacts pinned in `libs.versions.toml`; the game
  server runs Central in-process (`central.same-instance`). A server change that depends on a library change names
  it in `deps`; `hd submit` records the library head and tree in `submission.composite_json`, the job env carries
  `CENTRAL=<clone>:<head>` / `FILESTORE=<clone>:<head>`, the fork build includes that tree (Central through
  `build/central.init.gradle`, substituting the three artefacts explicitly; FileStore through
  `build/filestore.init.gradle`: the head is not included (its Gradle 7 build and its `filestore` project clash with the
  fork's type-safe accessors) but published by `tracks/filestore/track.sh publish` to a Maven directory, from which alone
  every `dev.or2` module it holds resolves at the version the head published, whatever `or2` the fork pins, the `all` POM included), and the key, the jobs' `T` and the image carry `_c<tree12>` / `_f<tree12>`. The test server image carries
  the composite. A library change that passed its gate and verdict merges into its own repo's staging (act.stage, no
  pins) on its own, dependents or not; that staging is the deploy's composite (a library with no staging yet: the heads
  staging's server changes were built with), so the next deploy carries it and marks it `live`. A server change's
  library deps merge there before it does. A candidate on staging records each library entry with the dep heads merged
  into it (`deps`); its composite follows the library's staging (Ledger.following) once those deps have landed there,
  so its key, build and judge move with the libraries' staging.
- The fork's Android RSProt module (a `local/android` pin of `net.rsprot:osrs-<rev>-*` resolved from the build copy's
  `.m2-rsprot`) is a commit of the RSProt clone (`RSPROT`, branch `android/<rev>`), tagged `android-<version>` with the
  version its `build.gradle.kts` states; a tag never moves, so the tree's pinned version names one commit and the build's
  key names the module. An untagged version is tagged on its first read, on the one commit of an `android/<rev>` branch
  bringing it in (`build.sh commit_of`), so no version committed waits on a separate tagging step. `build.sh rsprot` publishes a commit to `~/.cache/hd/rsprot/<commit>` (once, in a build slot),
  the build copies it into `.m2-rsprot`, `build.sh module <T>` prints the version and commit T pins, and `up` records it.
  Every tag made (`build.sh rsprot` given a commit, or `commit_of` on a first read) is pushed with its `android/<rev>` branch to `RSPROT_REMOTE` (`fork`,
  AlexPerrin/rsprot; never `origin`, blurite/rsprot), and a tag the clone lacks is fetched from there, so a fresh clone
  restores every pinned module.
- `tracks/central/track.sh` and `tracks/filestore/track.sh`: `build` (gradle assemble in a container, the shared
  Gradle home; `bash ./gradlew`, upstream commits it 100644), `test`, `publish` (FileStore: the head to its Maven directory), `gate` (`hd gate`), `up` (Central: the fork's staging built with the head; FileStore: the fork's and Central's staging built with the head;
  then the fork's `up`), `down`, `log`. Their seeds (track.md): judged claims, no-deferral, one-change, style and one
  in-game criterion (login; serves); scripted tests, evidence, subject, texts.
- Upstream, a library change reaches its own repo's package. One feature across repos (Central and the server) is
  sister PRs on one card and one approval; a server change building on a library's change of another feature waits
  in its package (`members_wait`) until that PR merges, and a server change then bumps the version.
- Library gates: `gradle test` on the candidate (FileStore's against the fork's live cache), the text criteria, fork
  CI. Judged criteria: from the gated build and the diff; a Central change from a server `up` built with it.
- Central PRs are held from upstream until the user lifts the hold (a `hold` row with `head NULL` per change, which
  hides the card of every feature it is a member of).
- The fork track's seed criteria (tracks/fork/track.md): judged ones each naming its skill, and scripted ones;
  `upstream` seeds only the packages (upstream's rules, the PR texts, CI on upstream main), `change` only the member
  changes (accuracy, in game), unmarked both (act.seed; a seed row of the other kind, from before its mark, is waived).
  A dev pushes `dev/<slug>` to the fork before `hd submit`, which
  refuses a local branch ahead of the pushed ref.
- The server-content inventory is `harness/goals/server-content.json`, a committed definition (one row per content unit
  of the cache: unit, source); the pass measures the goal by query (§14). The harness itself stays standard-library Python.
- The game image `or:<T>` is upstream's release bundle (release-server.yml's Gradle steps; `server.jar`, `game.yml`,
  `.data/` without raw-cache or key) run by `java -jar server.jar` on update-test-server.yml's ports: 43594 game, 9091
  Central link, 9090 http (the one setting beyond `game.example.yml`, its `central.http-port`).
- The live stack is the game image, Central and Postgres, one compose service. Every client takes `jav_config.ws` from
  Central, the deploy's template file through `OPENRUNE_JAV_CONFIG_URL_TEMPLATE=file://`. Embedded Central is the only sign-in (OIDC and game-session, tokens signed by the secret of
  `issuer.py key`, which game.yml's token-login block also holds; host ports 8084 http, 8443 https with that key's
  certificate), checked by `javcheck.py` on its `/jav_config.ws` and its OIDC discovery on both. Its `jav_config.ws`
  names 127.0.0.1 hosts, the sign-in params 11, 20, 22 and 28 as `http://127.0.0.1:8443/`: a desktop casts 11 and 22
  to https, and the APK (repacked with `SERVER=127.0.0.1:8443`, which `LOCAL_AUTH` lets speak http) reads them on its own
  loopback, where the client track's `up` maps 8443 to Central's http 8084 and 43594 to the game (`adb reverse`); the world list (param 17), which both take as written, is `http://127.0.0.1:8084/worldslist.ws`, 8084 mapped to itself on a mobile. The deploy adds world 256 beside 255 (as each fork `up` does), a world switch's target. A desktop on the live stack
  (`live-desktop`) and each desktop of a fork `up` sign in there by password as the slug's own account and log in by
  token with Play alone. Central keeps sessions in memory, so a fork `restart` is a down and a resumed up.
- The game clients are driven through upstream's OpenRune-Developer-Tools plugin, unmodified: the client repo's
  `host/plugins/devtools/build.sh` builds upstream's source at its pinned `REV` into the Android jar and the desktop's
  sideloaded jar (`tracks/client/build/build.sh`), every MCP tool of both clients being upstream's. Kept of ours, each
  because upstream lacks it: `mcp/devtools_bridge.py` (upstream speaks HTTP on one loopback port; the sessions need a
  stdio server that answers `tools/list` from a snapshot when no client runs, routes each call by `port` to one of many
  desktops with that up's bearer token and by `serial` to one of many mobiles, bounds every answer, wraps a tool's bare one as an MCP result, flags a dropped session after each desktop answer, and
  walks `walk_to` at any distance in minimap steps, upstream's needing the tile in the loaded scene); the client
  repo's mobile bridge `tools/devtools_mcp.py` (Android: upstream has no transport off the device, ours is stdio over `adb shell nc`),
  which `mcp/landed.py` runs as it landed (read at the client's base ref, never the clone's working tree), so a landed fix reaches the next call;
  `DevtoolsOwner.java` (below: upstream checks only the Origin header, no token, and opens URLs); the stub of its
  update check (`checkAsync`) in both builds, so no client reaches a host for it. Upstream changes to the plugin reach both clients by moving that `REV`.
- Every JVM of a test desktop carries `tracks/fork/server/DevtoolsOwner.java` as its `-javaagent`: the devtools
  endpoint answers its up's token alone, and no URL reaches the OS (`java.awt.Desktop`'s browse, open and mail, and any
  non-java command holding a URL, are refused, each a `[osrs-test] refused URL` line of `state/<slug>/refused-urls.log`).
- A test desktop connects as upstream's README Client Setup says: RSProx with a `~/.rsprox/proxy-targets.yaml` entry
  (id, name, `jav_config_url` the embedded Central's `/jav_config.ws`, `varp_count`, `revision`, the stack's modulus).
  Deviations: `game_server_port` (each up's own host port), `runelite_bootstrap_commithash` (the RuneLite of the served
  tree's revision, `track.sh runelite()`; RSProx maps none for ours; an unmapped revision starts no desktop), `binary_folder` (the recordings' folder), and RSProx (blurite/rsprox at `track.sh rsprox_commit`, built once into the template) run headless by `OsrsTestLauncher.java`, which selects
  that target and refuses one whose `jav_config_url` is not local (Privacy); for a token login it starts the target as
  one supporting Jagex accounts (a yaml entry cannot say so, and RSProx strips the client's `JX_*` variables otherwise).
- The reference deployment's (PRD H8) deviations beyond those above, each kept for its reason: the clients' `jav_config.ws`
  is the deploy's local template served by Central, not upstream's client.blurite.io (that config names Jagex hosts, and
  no client contacts Jagex: Privacy); Central's sign-in (OIDC, game-session) and token login are the fork's, not yet
  upstream's (held until the Central upstream hold lifts); the APK is the official app repacked (telemetry patch,
  `OPENRUNE=1 LOCAL_AUTH=1`, Central's modulus and loopback hosts), since upstream has no Android client.

## 12 Roles and alerts

| work | who | why a model |
|---|---|---|
| code for one change | **dev**, mode `code` | the work itself |
| the changes that close a goal's gap | **dev**, mode `plan`, on the goal's track | needs the track's skills; files `hd new`, no code |
| the criteria from the definition before code (every track) | **qa**, mode `criteria` | the evaluator states what the generator must meet |
| judged criteria | **qa**, mode `judge` | skepticism separate from the generator |
| a bulky lookup | **reader**, a run's sub-agent | context economy; read-only by its tool list |
| spawn, stop, restart | **orchestrator** | the autonomous loop's hands: one visible session that spawns exactly what `hd` lists; holds no state |
| the user's console: cards, questions, triage; the user's words; one-off changes the user directs | **driver** | manual: acts only on the user's word; `claude --agent driver` in the checkout, beside the orchestrator's pane |

A run is bound by the hook on its first Read or Bash naming `state/briefs/<id>.md` (or, failing that, on the run id
of its hand-back line), its transcript path recorded; from then on every Bash command of the run is prefixed with `hd scope
<id>`, with `HD_DIR` its own directory `state/runs/<id>/` (git-ignored; made by the hook, named in the brief, removed with the
run's scope) and `ANDROID_SERIAL` its change's mobile (`none` without one; `WSLENV` hands it to adb.exe). The session's
scratchpad is every run's, so no run writes there. Every agent's Bash command has `GIT_CEILING_DIRECTORIES=<checkout>/state`
exported, so git in a run's directory finds the scratch repo made there or none, never this checkout above it. **Devices**: the ups' records (`state/<slug>/serial`, `up.json`'s desktops) say whose
each mobile and desktop is. The hook refuses an agent's Bash or `osrs-devtools` call that names one of another change's:
its serial, or its port beside a word of adb, devtools or a host; in the command, or in any helper script the
command runs or that script runs or imports, variables filled in (hook.names); a path is looked for once, and
not in the directories earlier scripts named (a bare name is), so a long chain of scripts stays within the hook's timeout. Not read as naming: a git, hd or grep
command's own arguments, and committed code (a suite's fixtures). A name a script computes some other way is not seen. An agent of
no run has no device. Every Bash command of any agent, a run's reader included, runs with `HD_AGENT=<agent id>` exported: its shell
descends from the session's claude, so `hd` would find that session. Under it `hd` refuses the bare view, `hd restart` and
`hd tick` without `--dry-run`; the pass that `act.tick_later` starts behind an agent's command drops it. An agent interrupted in its console (the transcript's last line), or a run started before the earliest live
orchestrator row (none live: every started run), ends as a console death and its successor is listed. An agent whose run
ended by close or stop is denied every tool (the run's `ended` line tells the orchestrator to TaskStop it). The run ends
on its record: a `SubagentHandback` call whose message is the line (a wrong line is denied with the reason), or a
last message whose last line is the line at SubagentStop. An agent that stops without it while a background task is
pending is left alone (its notification resumes it); an idle one is asked once, and a second idle stop ends the run
without a record. `.claude/agents/orchestrator.md` is the whole definition: arm the inotify watch on `state/wake.orchestrator`; on a
wake, a hand-back or the watch's expiry run `hd` and act on each line: spawn as printed, take a `decide` line's recommended option by its printed `hd answer` once the fact it rests on holds, TaskStop an agent at its
one-line hand-back or its run's `ended` line, act on an alert (one only the user can clear becomes an `hd ask`), print one line per ended run, landing and alert, the user's updates; for each `live` line (the run, its agent, how long since its transcript moved, the transcript's path) judge whether the agent is moving its change toward its brief, inspecting transcript, processes and stack, and SendMessage or `hd stop` one that is not: a step that never ends sends no notification, so the judgment is the orchestrator's and no threshold stands in for it; on `drain` spawn nothing and run `hd restart` once no run of yours is live.
It never approves, closes but by a `decide` line, writes code, chats or waits on the user. `.claude/agents/driver.md` is the user's console
(`claude --agent driver` in the checkout, the pane beside the orchestrator's): it shows each card, question and
triage line as `hd` prints it, and no update unless asked, records the user's words (`hd new`, `hd answer`, `hd hold`, `hd triage`, `hd dismiss`,
`hd commit`) and makes the one-off changes the user directs. It acts on nothing by itself and spawns nothing. dev.md, qa.md and reader.md hold each role's steps, one wait rule (a step runs in the foreground; one still
running at 180 s is backgrounded by Claude Code and its notification resumes the run; game events by `wait_for`), and
the one hand-back line: `run <id>: submitted <sha>` | `run <id>: PASS` | `run <id>: FAIL <n> criteria` |
`run <id>: criteria agreed` | `run <id>: filed <slug>` | `run <id>: ask` | `run <id>: handoff`.

Sample brief (`state/briefs/212.md`):
```
# run 212: dev genie-355 (fork, P2)   step: CI failed at 306d7ed (Formatting)
clone ~/src/OpenRune-Server/.worktrees/genie-355   build copy …/genie-355-build   evidence ~/RuneHarness/evidence/genie-355
rules tracks/fork/track.md   skills accuracy, dupes, pr-text, probe, qa-server
## definition               (harness/changes/genie-355.md verbatim)
## criteria @candidate 9ac1…   (id  kind  result)
tests     scripted  ok
subject   scripted  ok
ci        scripted  FAIL: Formatting (spotless on genie/Genie.kt:41)
claims    judged    pass @306d7ed
dupes-3   judged    not judged
## since your last submission
answer 14 (the user): option b, waive dupes-3 "the lamp cannot be sold"
finding 2201 by <maintainer>: "Could you also …"  → criterion finding-2201 (judged)
## hand back exactly:  run 212: submitted <sha>
```

Harness defects are facts the pass computes into `alert` rows, one per `(kind, subject)`, with their evidence:

| kind | subject | computed from |
|---|---|---|
| `attempts` | kind:key | three `attempt` rows on one key or one cause with no result |
| `run-lost` | change | two runs of a change ended `console` or `stop` without a record |
| `runs-per-head` | change | more than five runs since the last submission |
| `ask-stale` | ask id | an ask still open after its change submitted twice |
| `denied` | run:rule | a hook denial of the user's commands (`hd approve`/`hd close` run by an agent; inside a quoted argument or a heredoc body fed to a non-shell it is text, after `-c` or `eval` or in a heredoc into a shell it runs); the event names the command |
| `fault` | run | `hd fault`: a run met a broken script or a step it could not do |
| `ci-runner` | gate key | fork CI failed three times at a step the head does not touch |
| `kpi` | metric | a metric past its target at the day's roll-up |
| `pin-conflict` | pin | upstream main no longer merges with staging |
| `quota` | api | GitHub refused on quota, or refused gh's login; a gate's CI read holds on either |
| `disk` | path | free space on a build disk below hd.yaml `free`: no build starts; the detail names the compaction |

`hd` prints an alert without a disposition once, to the orchestrator, which disposes of it once: a harness change,
`hd new --track harness --from-alert <id>` (carrying the evidence, fixed by a dev run and checked by the replay); a
dismissal, `hd dismiss <id> <why>`; or, when only the user can clear it, an `hd ask` the driver shows. The user may name
one to the driver, which then does what they say. An alert whose subject recurs after its
fix landed reprints as a regression. `hd kpi` is one query per metric of the harness goal (docs/PROBLEM.md §6), and, per track, the orientation of dev code runs before their first edit (an Edit, Write or Bash write): calls (median, mean) by category (search, read, `hd show`, git, brief and rules, other), the context tokens at that edit, the search-or-read share, and the runs calling `hd show` and how often, recorded in `run.usage_json` (`first_edit`) when the run ends; and per feature the runs of its members and packages and its cards; the `kpi` alert is its daily
roll-up.

## 13 The orchestrator's lifecycle

```mermaid
stateDiagram-v2
  [*] --> Starting : harness/orchestrator.sh runs `claude --agent orchestrator`
  Starting --> Serving : SessionStart hook → INSERT session(claude pid, definition digest)
  Serving --> Serving : wake / hand-back / user words → `hd` (delta since seen_event; the first: since the role's last, plus what is open) → act
  Serving --> Draining : hook: transcript past context_limit → drain_at\n pass: HEAD's orchestrator.md or .mcp.json ≠ session.definition → drain_at
  Draining --> Draining : `hd` lists no spawn; cards, questions, triage, alerts go on; live runs hand back
  Draining --> Ended : no live run of this session → `hd restart` → end_kind=restart, exit 0
  Serving --> Ended : user /exit → end_kind=exit
  Serving --> Ended : crash → end_kind=crash (pid gone, no end row)
  Ended --> Starting : restart or crash → orchestrator.sh loops
  Ended --> [*] : exit → orchestrator.sh stops
```

```bash
# harness/orchestrator.sh — run once by the user in their terminal, so the session and its agents are visible
cd "$(dirname "$(readlink -f "$0")")/.." || exit 1
systemctl --user show -p ExecStart hd-loop.service | grep -qF " $PWD/harness/hd.py tick" ||   # a timer of another checkout is replaced
  { systemctl --user stop hd-loop.timer hd-loop.service; systemctl --user reset-failed hd-loop.service; false; } ||
  systemd-run --user --unit hd-loop --on-calendar='*:*:00' python3 "$PWD/harness/hd.py" tick
n=0
while :; do
  n=$((n + 1)); unit=hd-orchestrator-$$-$n
  systemd-run --user --scope --quiet --collect --unit "$unit" -- claude --agent orchestrator --remote-control orchestrator "begin: arm the watch, then run hd and act on every line"
  systemctl --user stop "$unit.scope"      # what the session left behind (MCP servers, a watch) ends with it
  python3 harness/hd.py session-ended || break
done
```

- **Two terminals**: the user runs `harness/orchestrator.sh` in one (a VS Code pane, a termux tab), whose agent panel opens
  the transcript of every run it spawned and shows it coordinating, and `harness/driver.sh` in the other, the one the user
  types in. Each runs in its own tmux session (`rune-orchestrator`, `rune-driver`), attached when it already runs, so a
  dropped ssh keeps both; orchestrator.sh refuses while another orchestrator runs and starts Docker Desktop if its engine
  is down. Nothing else runs a session.
- **Loaded per role**: each session runs with `ENABLE_CLAUDEAI_MCP_SERVERS=false` (no claude.ai connectors) and `--settings
  .claude/roles/<role>.json`, which turns off every installed plugin and the skills the role does not use. The orchestrator
  keeps the project MCP servers, context7 and the track skills, which its runs inherit; the driver keeps context7,
  `context7-mcp` and `update-config`. A plugin or skill installed later loads in both until it is listed there.
- **Bind**: the SessionStart hook writes the `session` row with the claude pid, the role (`orchestrator` when that
  claude process's argv carries `--agent orchestrator`, else the event's agent_type; any other top-level session in the
  checkout is the `driver`) and the digest of `orchestrator.md` and `.mcp.json` it loaded (Claude Code reads both once,
  at start). One process owns one live row: a SessionStart of the row's own process again (any source: compact, resume)
  changes nothing, so its started_at and role stay; a session whose nearest claude already owns another live row is a
  nested claude and gets no row, except that process's /clear, which ends the old row and binds the new id. A resumed
  session id in a new process rebinds its row (live again, drain cleared) only once the old process is gone. `hd` finds
  its session by the calling pid's ancestry. A driver is
  never drained for a moved definition. The supervisor runs the session in a user scope so that a run's shell can be moved into
  the run's own scope, and starts the minute timer `hd-loop.timer` once, replacing one that runs another checkout's `hd` (its briefs would name that checkout's paths).
- **Delta view**: `hd` prints only lines with `event.id > session.seen_event` and advances it. A session's first `hd`
  (`seen_event` 0) starts from the highest `seen_event` of its role's sessions, so a session that never ran `hd` and the
  other role's views count for nothing, and prints again what is still open (`hd.still_open`): an undisposed alert, an
  unanswered ask or untriaged comment of an open change, a card awaiting the user's yes (`decide.card_waits`: the
  feature's latest, not approved, not held, at the package's present head). A card is otherwise shown once per
  (head, texts). A session's context grows with events, not with passes, and starts without the settled history.
- **Drain**: set by the PostToolUse hook when the transcript passes `context_limit`, or by the pass when HEAD's
  definition or MCP config differs from the session's blob. While draining, `plan` lists no spawn (runs die with
  their session), everything else proceeds, `hd` prints `drain` with the reason.
- **End**: `hd restart` once no run of the session is live writes `end_kind` and terminates the claude process; the
  SessionEnd hook writes `exit` for the user's own /exit, on the row of its own process only (a nested or resuming claude
  ending under the same id leaves the row open). The supervisor asks the ledger why and loops or stops. A crash is seen by `procs` (pid gone, no end row) and looped. Listed,
  unspawned runs survive as rows; the successor's first `hd` spawns them. There is no hand-off file: the ledger holds
  every card shown, question asked and alert disposed.

## 14 Goals

| goal | track | target | measured by |
|---|---|---|---|
| `client-api` | client | 100 | `track.sh measure`: the probe's share of `net.runelite.api` methods confirmed in the running app against the live test server |
| `server-content` | fork | 100 | a ledger query: inventory units (`harness/goals/server-content.json`) named in `units:` of a change landed with a passing verdict, over all units |
| `client-official` | client | 100 | `observe.official`: 100 when a client release tag `<OSRS build>-v<ours>` carries the latest official Android build, else 0; the tree is that build, so a new official build is archived from Google Play (`archive_due`: a measure job `<build>:archive`, tracks/client/official.py: apkeep with the user's account from `~/.config/RuneHarness/google-play.ini`, each APK Jagex-signed, into `~/osrs-plugins-reverse/<build>/`, never replaced; whether a build is archived and its directory come from the archive's `index.tsv`, which its `tools/protmap/index.py` rewrites after each build is moved in; a failure is an alert, `hd regate client-official` retries) and plans its port (the server revision first, then the client port and release) |

A goal file is `slug`, `track`, `target`, `measure` (`script`: a job `track.sh measure <goal>` whose last act is `hd
measure <goal> <tree> <value> <report>`; `query`: the pass computes it; `official`: the pass's observation writes it, its job archives the build) and a body. A goal is measured on its track's
live tree (the base branch; staging for a server track): one `measure` row per tree (`measure_due`, keyed
`<tree>:<recipe>`); a goal below target with no open change naming it (`goal:`) lists one dev run in plan mode
(`plan_due`, Action change `goal:<slug>`), whose brief is the goal's body and whose hand-back is `filed <slug>`;
`hd new --goal <goal> --units …` names the goal a change serves. `hd` prints each goal's latest measure.
