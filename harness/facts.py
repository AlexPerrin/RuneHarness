"""What is known about a change, read from its folder and its repo's git, and the one next step it implies
(docs/ARCHITECTURE.md "Where each fact lives"). Reads only, but for mark(), the one writer of refs/hd/."""
import dataclasses
import fcntl
import functools
import glob
import hashlib
import json
import os
import re
import subprocess
import time

import yaml

import store
from store import ROOT

CONFIG = os.environ.get("HD_CONFIG") or os.path.join(ROOT, "hd.yaml")
ME = "Alex Perrin <44126061+AlexPerrin@users.noreply.github.com>"
IDENTITY = {f"GIT_{who}_{k}": v for who in ("AUTHOR", "COMMITTER") for k, v in zip(("NAME", "EMAIL"), ME[:-1].split(" <"))}
TIERS = ("P0", "P1", "P2", "P3", "P4")


class GitError(Exception):
    pass


def git(path: str, *args, ok=(0,), stdin=None) -> str:
    r = subprocess.run(["git", "-C", path, *args], input=stdin, capture_output=True, text=True, env={**os.environ, **IDENTITY})
    if r.returncode not in ok:
        raise GitError(f"git {' '.join(args[:4])}: {(r.stderr or r.stdout).strip()[-400:]}")
    return r.stdout.strip("\n ")   # not strip(): it eats the \x1f that separates fields


@dataclasses.dataclass(frozen=True)
class Repo:
    key: str
    path: str
    remote: str          # where live and dev branches are pushed
    live: str            # the branch a landing moves, on that remote
    base: str            # the ref a dev branch starts from
    prefix: str = "dev"
    upstream: str = ""   # owner/name on GitHub, where a feature's PR goes
    releases: bool = False   # its upstream takes a feature as a release of the live commit, not as a PR
    pins: tuple = ()
    check: str = "./check"   # run in the merged tree
    replay: str = 'python3 "$HD_ROOT/stack/verify.py"'   # replays the changes it is given on the merged tree, run in it
    deploy: str = ""     # makes what runs equal live
    running: str = ""    # prints the commit that runs
    page: str = ""       # the repo's status page, a file of its tree: its rows are the units, their marks whether each is added
    added: str = ""      # for a symbol the page counts but does not list: exit 0 when the code at $HD_LIVE holds "$1"
    server: bool = False   # its changes are live once the test server runs them
    locked_in: str = ""  # a library: the repo whose stack.lock names its live commit
    gamevals: bool = False
    drives: bool = False   # this harness may push its live branch

    @property
    def live_ref(self) -> str:
        return f"refs/remotes/{self.remote}/{self.live}"


@dataclasses.dataclass(frozen=True)
class Config:
    repos: dict
    agents: int
    builds: int
    hold: str
    free: int
    context_limit: int
    clients: dict
    changes: str
    bots: tuple


def config(path: str = "") -> Config:
    path = path or CONFIG
    raw, here = yaml.safe_load(open(path)), os.path.dirname(os.path.abspath(path))
    place = lambda p: os.path.normpath(os.path.join(here, os.path.expanduser(p)))
    repos = {k: Repo(key=k, drives=k in raw["drives"], **{**v, "path": place(v["path"]), "pins": tuple(v.get("pins", ()))}) for k, v in raw["repos"].items()}
    if stray := set(raw["drives"]) - set(repos):
        raise SystemExit(f"hd.yaml: drives names no repo: {', '.join(sorted(stray))}")
    return Config(repos, raw["agents"], raw.get("builds", 0), raw["hold"], raw.get("free", 0), raw["context_limit"], raw.get("clients", {}),
                  place(raw.get("changes", "changes")), tuple(raw.get("bots", ())))


@dataclasses.dataclass(frozen=True)
class Change:
    slug: str
    repo: Repo
    dir: str
    title: str
    priority: str = "P2"
    deps: tuple = ()
    feature: str = ""
    goal: str = ""
    hold: str = ""
    closed: str = ""
    units: tuple = ()     # what of the product it adds, by the exact symbol the repo's progress counts (npc.herquin)
    members: tuple = ()   # a feature's package: the slugs it carries

    @property
    def branch(self) -> str:
        return self.feature if self.members else f"{self.repo.prefix}/{self.slug}"

    def read(self, name: str) -> str:
        try:
            with open(os.path.join(self.dir, name)) as f:
                return f.read()
        except FileNotFoundError:
            return ""

    @property
    def criteria(self) -> list:
        """What done means. A package's are standing: its texts against its head, which only a reader can judge."""
        own = json.loads(self.read("criteria.json") or "[]")
        return own or [dict(x) for x in STANDING["release" if self.repo.releases else "pr"]] if self.members else own

    @property
    def criteria_digest(self) -> str:
        return hashlib.sha256(self.read("criteria.json").encode()).hexdigest()[:12]

    @property
    def asks(self) -> list:
        return yaml.safe_load(self.read("ask.yaml") or "[]") or []


TEXT = "a text's claims are read against the commit: no program holds what a sentence means"
STANDING = {   # a package's criteria (the pr-text skill): none is written, none is replayed
    "pr": [{"id": "claims", "text": "every claim of the title, body and comment is true of the head", "source": "upstream's template and rules", "judged": TEXT},
           {"id": "one-change", "text": "one feature, nothing unrelated, no commit of another PR, a pin or a fork-only change", "source": "upstream's rules", "judged": TEXT},
           {"id": "no-deferral", "text": "nothing a reviewer reported or the feature needs is left for later", "source": "upstream's rules", "judged": TEXT},
           {"id": "net-change", "text": "the comment covers the net change since the last published head", "source": "the last card", "judged": TEXT}],
    "release": [{"id": "notes-needs", "text": "the notes say what the release needs to run", "source": "the release's files", "judged": TEXT},
                {"id": "notes-changes", "text": "the notes name each member's change, and nothing that is not in the commit", "source": "the members", "judged": TEXT}]}
FIELDS = {"track", "priority", "deps", "feature", "goal", "hold", "closed", "units"}


def parse(folder: str, cfg: Config) -> Change:
    """changes/<slug>/change.md: front matter, then the title and body."""
    slug = os.path.basename(folder.rstrip("/"))
    text = open(os.path.join(folder, "change.md")).read()
    m = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
    if not m:
        raise SystemExit(f"{slug}: change.md has no front matter")
    f = yaml.safe_load(m[1]) or {}
    if bad := set(f) - FIELDS:
        raise SystemExit(f"{slug}: unknown front matter: {', '.join(sorted(bad))}")
    if f.get("track") not in cfg.repos or f.get("priority", "P2") not in TIERS:
        raise SystemExit(f"{slug}: track must be one of {', '.join(cfg.repos)} and priority P0 to P4")
    title = next((line[2:].strip() for line in m[2].splitlines() if line.startswith("# ")), slug)
    return Change(slug, cfg.repos[f["track"]], folder, title, f.get("priority", "P2"), tuple(f.get("deps") or ()),
                  *(str(f.get(k) or "") for k in ("feature", "goal", "hold", "closed")), tuple(f.get("units") or ()))


def changes(cfg: Config) -> dict:
    return {c.slug: c for c in (parse(os.path.dirname(p), cfg) for p in sorted(glob.glob(os.path.join(cfg.changes, "*", "change.md"))))}


def packages(cfg: Config, all: dict) -> dict:
    """One change per feature and repo with an upstream, its members in dependency order; it takes their best tier."""
    groups = {}
    for c in all.values():
        if c.feature and c.repo.upstream and not c.closed:
            groups.setdefault((c.feature, c.repo.key), []).append(c)
    out = {}
    for (feature, key), members in groups.items():
        slugs, order = {m.slug for m in members}, []
        def visit(s):
            for d in all[s].deps:
                if d in slugs and d not in order:
                    visit(d)
            if s not in order:
                order.append(s)
        for m in members:
            visit(m.slug)
        slug = f"pr-{feature.replace('/', '-')}-{key}"
        out[slug] = Change(slug, cfg.repos[key], os.path.join(cfg.changes, slug), feature, min(m.priority for m in members),
                           feature=feature, members=tuple(order), hold=next((m.hold for m in members if m.hold), ""))
    return out


def save(folder: str, message: str) -> None:
    """Commit what a change's folder holds, and nothing else of the checkout; one at a time, since they share an index."""
    root = os.path.dirname(folder)
    if not os.path.isdir(folder):
        return
    with open(os.path.join(root, ".lock"), "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)   # freed when the process dies
        git(root, "add", "-A", "--", folder)
        if git(root, "status", "--porcelain", "--", folder):
            git(root, "commit", "-q", "--no-verify", "-m", message, "--", folder)


def agreed(c) -> list:
    """The criteria as `hd criteria` froze them before the code, or an answer last wrote them: [] until then."""
    root = os.path.dirname(c.dir)
    at = git(root, "log", "-1", "--format=%H", "-E", f"--grep=^{re.escape(c.slug)}: (criteria|PASS|FAIL|answered .*)$", "--", c.dir, ok=(0, 128))
    return json.loads(at and git(root, "show", f"{at}:./{c.slug}/criteria.json", ok=(0, 128)) or "[]")


def moved_goal(c) -> str:
    """'' while the criteria still ask what was frozen before the code or the user last wrote there, else the first that does
    not. How a scenario gets there (its other steps) is the dev's to correct on the first server that can play it."""
    asks = lambda text: {x["id"]: ({k: v for k, v in x.items() if k != "steps"}, bool(x.get("steps")), [s for s in x.get("steps", []) if "expect" in s])
                         for x in json.loads(text or "[]")}
    root, path = os.path.dirname(c.dir), f"./{c.slug}/criteria.json"
    at = git(root, "log", "-1", "--format=%H", "-E", f"--grep=^{re.escape(c.slug)}: (criteria|PASS|FAIL|answered .*)$", "--", c.dir, ok=(0, 128))
    if not at:
        return ""
    was, now = asks(git(root, "show", f"{at}:{path}", ok=(0, 128))), asks(c.read("criteria.json"))
    return next((i for i in [*was, *now] if was.get(i) != now.get(i)), "") if was else ""


# ---- marks: annotated tags under refs/hd/, which no plain push sends ----

@dataclasses.dataclass(frozen=True)
class Mark:
    oid: str
    commit: str
    data: dict


def read_marks(repo: Repo, prefix: str) -> list:
    """The marks under a ref prefix, oldest first."""
    out = git(repo.path, "for-each-ref", "--sort=version:refname", "--format=%(objectname) %(*objectname)", prefix)
    marks = []
    for line in out.splitlines():
        oid, commit = line.split()
        marks.append(Mark(oid, commit, json.loads(git(repo.path, "cat-file", "tag", oid).split("\n\n", 1)[1])))
    return marks


def mark(repo: Repo, ref: str, commit: str, data: dict, replaces: str = "") -> str:
    """Write one mark; replaces: the oid it takes the place of (none: the ref must not exist yet)."""
    body = f"object {commit}\ntype commit\ntag {ref.removeprefix('refs/')}\ntagger {ME} {int(time.time())} +0000\n\n{json.dumps(data, indent=1)}\n"
    oid = git(repo.path, "mktag", stdin=body)
    git(repo.path, "update-ref", ref, oid, replaces or "0" * 40)
    return oid


def ready(c: Change):
    return next(iter(read_marks(c.repo, f"refs/hd/{c.slug}/ready")), None)


def verdicts(c: Change) -> list:
    return read_marks(c.repo, f"refs/hd/{c.slug}/verdict/")


def result(c: Change) -> dict:
    """How the change's scenarios, as they are now, last ended on a tree: {tree, commit, passed}, or {}. One table for the
    premise, the landing's replay and progress; a cache: without it they are played again."""
    try:
        with open(os.path.join(store.STATE, "result", c.repo.key, f"{c.slug}-{c.criteria_digest}.json")) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def set_result(c: Change, tree: str, commit: str, passed: bool) -> None:
    path = os.path.join(store.STATE, "result", c.repo.key, f"{c.slug}-{c.criteria_digest}.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".new", "w") as f:
        json.dump({"tree": tree, "commit": commit, "passed": passed}, f)
    os.replace(path + ".new", path)


def _plain(cell: str) -> str:
    """A cell's name: no image, link, bold or code marks."""
    cell = re.sub(r"<[^>]+>", "", cell)
    return re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", cell).replace("*", "").replace("`", "").strip()


@functools.lru_cache(maxsize=None)
def units(repo: Repo, commit: str) -> dict:
    """The rows of the repo's status page as the commit holds it: unit -> whether it is added. A row is one marked 🟢 or 🔴,
    one of a table with done and total columns (added when they are equal), a checklist line (under its group's name), or a
    name in a folded list of those not started."""
    r = subprocess.run(["git", "-C", repo.path, "show", f"{commit}:{repo.page}"], capture_output=True, text=True) if repo.page and commit else None
    out, group, cols, rest = {}, "", None, False
    for line in r.stdout.splitlines() if r and not r.returncode else ():
        if m := re.search(r"<summary>.*?<b>(.+?)</b>", line):
            rest = bool(re.fullmatch(r"\d+ not started", m[1]))
            group = "" if rest else m[1]
        elif "</details>" in line:
            group, rest = "", False
        elif rest and " · " in line:
            out.update({_plain(x): False for x in line.split(" · ")})
        elif m := re.match(r"\s*- \[([ xX])\] (.+)", line):
            out[(group + "/" if group else "") + _plain(m[2])] = m[1] != " "
        if not line.startswith("|"):
            cols = None
            continue
        cells = [x.strip() for x in line.strip().strip("|").split("|")]
        low = [x.lower() for x in cells]
        if all(re.fullmatch(r":?-+:?", x) for x in cells):
            continue
        if cells[0] in ("🟢", "🔴") and len(cells) > 1:
            out[_plain(cells[1])] = cells[0] == "🟢"
        elif "total" in low and (done := next((i for i, x in enumerate(low) if x in ("done", "implemented")), None)) is not None:
            cols = (done, low.index("total"))
        elif cols and len(cells) > max(cols):
            n = [cells[i].replace(",", "") for i in cols]
            if all(x.isdigit() for x in n):
                out[_plain(cells[0])] = n[0] == n[1]
    return out


@functools.lru_cache(maxsize=None)
def holds(repo: Repo, commit: str, unit: str) -> bool:
    """The code at a commit holds the unit: its row on the repo's status page says so; a symbol the page does not list is
    asked of the repo's own rule. A read of the tree, nothing built and nothing run."""
    page = units(repo, commit)
    if unit in page:
        return page[unit]
    return bool(repo.added) and subprocess.run(["sh", "-c", repo.added, "added", unit], cwd=repo.path, capture_output=True, env={**os.environ, "HD_LIVE": commit}).returncode == 0


def added(c: Change) -> bool:
    """Live already holds a unit the change is to add, and it has no code yet: only then is a replay on live worth its time,
    to learn whether what is there also does what the criteria ask."""
    live = live_commit(c.repo)
    return (not c.members and not tip(c) and not judged(c) and any(x.get("steps") for x in c.criteria)
            and bool(live) and any(holds(c.repo, live, u) for u in c.units))


def close(c: Change, why: str) -> None:
    """Write `closed` into the change's front matter and commit its folder."""
    front, body = re.match(r"---\n(.*?)\n---\n(.*)", c.read("change.md"), re.S).groups()
    with open(os.path.join(c.dir, "change.md"), "w") as f:
        f.write("---\n" + yaml.safe_dump({**(yaml.safe_load(front) or {}), "closed": why}, sort_keys=False) + "---\n" + body)
    save(c.dir, f"{c.slug}: closed")


def set_ready(c: Change) -> Mark:
    """The dev's mark on the branch's tip. It names the mark it replaces, so marking the same commit again is a new mark."""
    old = ready(c)
    mark(c.repo, f"refs/hd/{c.slug}/ready", tip(c), {"replaces": old.oid if old else ""}, old.oid if old else "")
    return ready(c)


def add_verdict(c: Change, ok: bool, rows: list, by: str) -> Mark:
    r, n = ready(c), len(verdicts(c)) + 1
    mark(c.repo, f"refs/hd/{c.slug}/verdict/{n}", r.commit, {"ready": r.oid, "criteria": c.criteria_digest, "ok": ok, "by": by, "rows": rows})
    return verdicts(c)[-1]


def current_verdict(c: Change):
    """The last verdict while it names the current ready mark and the current criteria, else None."""
    r, vs = ready(c), verdicts(c)
    v = vs[-1] if vs else None
    return v if v and r and v.data["ready"] == r.oid and v.data["criteria"] == c.criteria_digest else None


# ---- git ----

def tip(c: Change) -> str:
    return git(c.repo.path, "rev-parse", "-q", "--verify", f"refs/heads/{c.branch}^{{commit}}", ok=(0, 1))


def has_code(c: Change) -> bool:
    """The branch holds a commit its base does not."""
    at = tip(c)
    return bool(at) and git(c.repo.path, "rev-list", "--count", f"{c.repo.base}..{at}") != "0"


def is_ancestor(repo: Repo, a: str, b: str) -> bool:
    r = subprocess.run(["git", "-C", repo.path, "merge-base", "--is-ancestor", a, b], capture_output=True)
    return r.returncode == 0   # 128: a commit this clone does not have is no ancestor


def fetch(repo: Repo) -> None:
    git(repo.path, "fetch", "-q", repo.remote, repo.live)


@functools.lru_cache(maxsize=None)
def landings(repo: Repo, live: str) -> dict:
    """slug → its landing commit on live's own line, unless a later one reverted it. A trailer inside a merged branch is
    not on that line, so no dev commit can claim a landing."""
    out = git(repo.path, "log", "--first-parent", "--format=%H%x1f%(trailers:key=Change,valueonly,separator=%x2c)%x1f%(trailers:key=Reverts-Change,valueonly,separator=%x2c)%x1e",
              "-E", "--grep=^(Reverts-)?Change: ", live)
    done = {}
    for rec in out.split("\x1e"):
        if rec.strip():
            sha, landed, reverted = rec.strip("\n").split("\x1f")
            for slug, value in [(s, "") for s in reverted.split(",") if s] + [(s, sha) for s in landed.split(",") if s]:
                done.setdefault(slug, value)   # newest first
    return {s: sha for s, sha in done.items() if sha}


def live_commit(repo: Repo) -> str:
    return git(repo.path, "rev-parse", "-q", "--verify", f"{repo.live_ref}^{{commit}}", ok=(0, 1))


def lock(repo: Repo, ref: str) -> dict:
    """stack.lock at a ref of the server: the library commits that tree is built with."""
    return yaml.safe_load(git(repo.path, "show", f"{ref}:stack.lock", ok=(0, 128)) or "{}") or {}


def landing(cfg: Config, c: Change) -> str:
    """The commit that made the change live, or ''. A library's change is live once the server's stack.lock holds it."""
    live = live_commit(c.repo)
    sha = landings(c.repo, live).get(c.slug, "") if live else ""
    if sha and c.repo.locked_in:
        server = cfg.repos[c.repo.locked_in]
        named = lock(server, server.live_ref).get(c.repo.key, "")
        return sha if named and is_ancestor(c.repo, sha, named) else ""
    return sha


def running(repo: Repo) -> str:
    """The commit the repo's deployment reports, or '' when nothing answers."""
    r = subprocess.run(repo.running, shell=True, cwd=ROOT, capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


# ---- the next step ----

@dataclasses.dataclass(frozen=True)
class Step:
    kind: str        # done | wait | run | land | card
    why: str = ""
    role: str = ""
    mode: str = ""


def unmet(cfg: Config, all: dict, c: Change) -> str:
    for d in c.deps:
        dep = all.get(d)
        if not dep:
            return f"dep {d} has no folder"
        if dep.closed:
            continue
        sha = landing(cfg, dep)
        if not sha:
            return f"dep {d} has not landed"
        if dep.repo.server and not c.repo.server:   # only the test server reaches a client
            server = cfg.repos[dep.repo.locked_in] if dep.repo.locked_in else dep.repo
            now = running(server)
            held = lock(server, now).get(dep.repo.key, "") if now and dep.repo.locked_in else now
            if not held or not is_ancestor(dep.repo, sha, held):
                return f"dep {d} is not on the test server yet"
    return ""


def judged(c) -> list:
    """The criteria no program decides: those with neither steps to replay nor paths the landing holds the change to."""
    return [x["id"] for x in c.criteria if not x.get("steps") and not x.get("paths")]


def next_step(cfg: Config, all: dict, c: Change) -> Step:
    if c.closed or (not c.members and landing(cfg, c)):
        return Step("done", c.closed)
    if c.members and (left := [m for m in c.members if not landing(cfg, all[m])]):
        return Step("wait", f"members not landed: {', '.join(left)}")
    if why := c.hold and f"held: {c.hold}" or unmet(cfg, all, c) or next((f"ask: {a['text']}" for a in c.asks if not a.get("answer")), ""):
        return Step("wait", why)
    if not c.members and not agreed(c):   # written first, from the sources, by the run that then builds to them
        return Step("run", "no criteria: they come first", "dev", "code")
    at, r = tip(c), ready(c)
    if added(c):   # live holds its unit: does it also do what the criteria ask? Played once, never again as live moves
        res = result(c)
        if not res:
            return Step("premise", f"live already holds {', '.join(c.units)}: its scenarios are played there before any code")
        if res["passed"]:
            return Step("wait", f"its scenarios pass on live {res['commit'][:7]} with no code: nothing to build. Close it, or criteria that show what is missing")
    if not at or not r or r.commit != at:
        return Step("run", f"{c.branch} is not marked ready" if at else "no code", "dev", "code")
    v = current_verdict(c)
    if not v and not c.members and not judged(c):
        return Step("land", f"ready at {at[:7]}, nothing to judge: its check and its scenarios decide")
    if not v:
        return Step("run", f"ready at {at[:7]}, no verdict", "qa", "judge")
    if not v.data["ok"]:
        failed = [x["id"] for x in v.data["rows"] if not x["ok"]]
        return Step("run", f"failed at {at[:7]}: {', '.join(failed)}", "dev", "code")
    return Step("card" if c.members else "land", f"passed at {at[:7]}")


def order(all: dict) -> list:
    """Every open change, harness first, then packages, then the rest, each at the best tier of what waits on it."""
    best = {s: c.priority for s, c in all.items()}
    moved = True
    while moved:
        moved = False
        for c in all.values():
            for d in c.deps:
                if d in best and not c.closed and best[c.slug] < best[d]:
                    best[d], moved = best[c.slug], True
    rank = lambda c: 0 if c.repo.key == "harness" else 1 if c.members else 2
    return [(best[c.slug], c) for c in sorted(all.values(), key=lambda c: (rank(c), best[c.slug], c.slug))]
