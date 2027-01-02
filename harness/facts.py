"""What is known about a change, read from its folder, its repo's git and, for a PR it builds on, GitHub, and the one next step it implies
(docs/ARCHITECTURE.md "Where each fact lives"). Reads only, but for mark(), the one writer of refs/hd/."""
import contextlib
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


def git(path: str, *args, ok=(0,), stdin=None, **env) -> str:
    r = subprocess.run(["git", "-C", path, *args], input=stdin, capture_output=True, text=True, env={**os.environ, **IDENTITY, **env})
    if r.returncode not in ok:
        raise GitError(f"git {' '.join(args[:4])}: {(r.stderr or r.stdout).strip()[-400:]}")
    return r.stdout.strip("\n ")   # not strip(): it eats the \x1f that separates fields


@dataclasses.dataclass(frozen=True)
class Repo:
    key: str
    path: str
    remote: str          # where live and dev branches are pushed
    live: str            # the branch a landing moves, on that remote
    base: str            # its main as upstream has it: a package starts there, a change where live has merged it (start)
    prefix: str = "dev"
    upstream: str = ""   # owner/name on GitHub, where a feature's PR goes
    releases: tuple = ()   # its upstream takes a feature as a release, not as a PR: (file of the tree its check left, the name it is attached under)
    build: str = ""      # prints the official build that the commit $HD_LIVE is made from: a release is named by it
    news: str = ""       # makes a change of what is new outside; with --due it says what that is, or nothing
    pins: tuple = ()
    check: str = "./check"   # run in the merged tree
    alone: str = ""      # a PR's package: run in its head as it is, before its card, where upstream's tree does not hold the check; else `check`
    replay: str = 'python3 "$HD_ROOT/stack/verify.py"'   # replays the changes it is given on the merged tree, run in it
    deploy: str = ""     # makes what runs equal live
    running: str = ""    # prints the commit that runs, and after it what else a deploy would change
    define: str = ""     # prints the units the sources show, a JSON object a line: {id, kind, source, symbols, of}
    format: str = ""     # given a commit, the one whose settings hold, and files: prints the tree of the first with those files formatted
    built: tuple = ()    # the files the check leaves in its worktree that the replay plays and the deploy installs: kept by tree (land.py)
    spawns: str = ""     # the folder of the tree that places NPCs in the world: a unit none of whose symbols it names is not there to act on
    added: str = ""      # exit 0 when the code at $HD_LIVE references the symbol "$1": read from the tree, nothing run
    server: bool = False   # its changes are live once the test server runs them
    locked_in: str = ""  # a library: the repo whose stack.lock names its live commit
    publish: str = ""    # a library: leaves the commit of the tree it runs in where the server's check reads it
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
    disk: str            # where what the builds write ends up: `free` is read there
    holds: dict          # the virtual disks that are files on it, each with the `df` that shows its inside
    context_limit: int
    clients: dict
    changes: str
    bots: tuple
    recordings: str = ""   # the folder of RSProx recordings of the official game, decoded to text: a source of units, and what a replay is compared with


def config(path: str = "") -> Config:
    path = path or CONFIG
    raw, here = yaml.safe_load(open(path)), os.path.dirname(os.path.abspath(path))
    place = lambda p: os.path.normpath(os.path.join(here, os.path.expanduser(p)))
    repos = {k: Repo(key=k, drives=k in raw["drives"], **{**v, "path": place(v["path"]), "pins": tuple(v.get("pins", ())), "built": tuple(v.get("built", ())), "releases": tuple(v.get("releases", {}).items())}) for k, v in raw["repos"].items()}
    if stray := set(raw["drives"]) - set(repos):
        raise SystemExit(f"hd.yaml: drives names no repo: {', '.join(sorted(stray))}")
    return Config(repos, raw["agents"], raw.get("builds", 0), raw["hold"], raw.get("free", 0), place(raw.get("disk", "/")), raw.get("holds", {}), raw["context_limit"], raw.get("clients", {}),
                  place(raw.get("changes", "changes")), tuple(raw.get("bots", ())), place(raw["recordings"]) if raw.get("recordings") else "")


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
    units: tuple = ()     # the units of the definition of done it makes true (dialogue:Herquin)
    members: tuple = ()   # a feature's package: the slugs it carries
    refused_by: str = ""  # of a finding: what refuses the same one next time, "rule|scenario|question|none: <what, or why>"
    replaced: tuple = ()  # the features that take its feature's place: its PR is closed, naming theirs

    @property
    def branch(self) -> str:
        return self.feature if self.members else f"{self.repo.prefix}/{self.slug}"

    def read(self, name: str) -> str:
        of, _, played = os.environ.get("HD_PROPOSED", "").partition(" ")
        if name == "criteria.json" and of == self.slug:   # a check plays a proposal (propose)
            with open(played) as f:
                return f.read()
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
           {"id": "one-change", "text": "one feature, nothing unrelated, no commit of another PR but those it builds on, no pin and no fork-only change", "source": "upstream's rules", "judged": TEXT},
           {"id": "no-deferral", "text": "nothing a reviewer reported or the feature needs is left for later", "source": "upstream's rules", "judged": TEXT},
           {"id": "net-change", "text": "the comment covers the net change since the last published head", "source": "the last card", "judged": TEXT},
           {"id": "reviewed", "text": "its data and its tests answer the questions of harness/brief/judge.md on what upstream's reviews find", "source": "upstream's AGENTS.md and its reviews",
            "judged": "whether data is already elsewhere, and what a test would miss, takes a reader of both"}],
    "release": [{"id": "notes", "text": "what the notes' few lines say is true of that build, the server it needs and what changed since the release before it among them, and their links open once the head is tagged",
                 "source": "the head, git log --first-parent to it from the release before it, and the API probe's report of its tree", "judged": TEXT}]}
FIELDS = {"track", "priority", "deps", "feature", "goal", "hold", "closed", "units", "refused_by", "replaced"}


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
                  *(str(f.get(k) or "") for k in ("feature", "goal", "hold", "closed")), tuple(f.get("units") or ()), refused_by=str(f.get("refused_by") or ""), replaced=tuple(f.get("replaced") or ()))


def changes(cfg: Config) -> dict:
    return {c.slug: c for c in (parse(os.path.dirname(p), cfg) for p in sorted(glob.glob(os.path.join(cfg.changes, "*", "change.md"))))}


def packages(cfg: Config, all: dict) -> dict:
    """One change per feature and repo with an upstream, its members in dependency order; it takes their best tier. It has no
    change.md: what else it waits for is what the answers on it say."""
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
        p = Change(slug, cfg.repos[key], os.path.join(cfg.changes, slug), "; ".join(all[s].title for s in order), min(m.priority for m in members),
                   feature=feature, members=tuple(order), hold=next((m.hold for m in members if m.hold), ""),
                   replaced=tuple(dict.fromkeys(f for m in members for f in m.replaced)))
        out[slug] = dataclasses.replace(p, deps=tuple(dict.fromkeys(what for _, kind, what in effects(p) if kind == "dep")))
    return out


def save(folder: str, message: str, always: bool = False) -> None:
    """Commit what a change's folder holds, and nothing else of the checkout; one at a time, since they share an index.
    `always`: the message is itself the fact, so it is committed where the folder already is."""
    root = os.path.dirname(folder)
    if not os.path.isdir(folder):
        return
    with open(os.path.join(root, ".lock"), "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)   # freed when the process dies
        git(root, "add", "-A", "--", folder)
        if always or git(root, "status", "--porcelain", "--", folder):
            git(root, "commit", "-q", "--no-verify", "--allow-empty", "-m", message, "--", folder)


def agreed_at(c) -> str:
    """The commit that holds the criteria as `hd criteria` last froze them before the code, or an answer last wrote them: '' until then."""
    return git(os.path.dirname(c.dir), "log", "-1", "--format=%H", "-E", f"--grep=^{re.escape(c.slug)}: (criteria|answered .*)$", ok=(0, 128))   # no path: a freeze may commit no file


def agreed(c) -> list:
    at = agreed_at(c)
    return json.loads(at and git(os.path.dirname(c.dir), "show", f"{at}:./{c.slug}/criteria.json", ok=(0, 128)) or "[]")


def moved(was: list, now: list, ids=None) -> str:
    """The first criterion (of `ids`) that is not the same in both lists, or ''."""
    was, now = ({x["id"]: x for x in rows} for rows in (was, now))
    return next((i for i in (ids if ids is not None else [*was, *now]) if was.get(i) != now.get(i)), "")


def edited(c) -> str:
    """'' while criteria.json is the list that was agreed, else the first criterion that is not and how it is put back."""
    was = agreed(c)
    return was and (i := moved(was, c.criteria)) and (f"criterion {i} is not as it was frozen, or an answer left it: git -C {os.path.dirname(c.dir)} checkout {agreed_at(c)[:12]} -- {c.slug}/criteria.json "
                                                      "puts it back; with no code yet, hd criteria freezes it again. A correction, of a route too, is a file of its own: land.py --check --propose plays it, hd ask --propose asks for it") or ""


def listed(rows: list) -> str:
    """criteria.json's text."""
    return json.dumps(rows, indent=1) + "\n"


def corrected(rows: list, propose: list) -> list:
    """The criteria with those a proposal names in their place, its new ones after them."""
    return list({x["id"]: x for x in (*rows, *propose)}.values())


def propose(c, file: str) -> None:
    """From here on, in what this process starts too, the change's criteria are the agreed ones as the file corrects them; criteria.json
    stays. They are the text an answer would write, so what passed is kept under that list and no other. A copy beside the file, named by
    what it holds: the file may be edited meanwhile."""
    with open(file) as f:
        text = listed(corrected(agreed(c), json.load(f)))
    path = f"{os.path.abspath(file)}.{hashlib.sha256(text.encode()).hexdigest()[:12]}"
    with open(path, "w") as f:
        f.write(text)
    os.environ["HD_PROPOSED"] = f"{c.slug} {path}"


def effects(c) -> list:
    """(question, kind, what) of each answer on the change: `dep x` is the kind `dep` and the change `x`."""
    return [(q, *next((o.get("effect", "") for o in q["options"] if o["id"] == q.get("answer")), "").partition(" ")[::2]) for q in c.asks]


def decided(c) -> list:
    """The criteria an answer on the change waived, added or edited."""
    out = []
    for q, kind, what in effects(c):
        out += [x["id"] for x in q.get("propose", ())] if kind == "correct" else [what] if kind in ("waive", "add", "accept-difference") else []
    return out


# ---- branch heads and marks ----

seen = None   # inside one_read: a repo's path -> its refs


@contextlib.contextmanager
def one_read():
    """Inside it a repo's branch heads and marks are read once, so a step, the head it is said of and that head's marks are of one
    moment, whatever a run commits meanwhile. For what only reads them: a ref written inside it is not seen."""
    global seen
    seen = {}
    try:
        yield
    finally:
        seen = None


def refs(repo: Repo, under: str) -> list:
    """(name, object, commit) of the branch or mark of that name and of those under it, in version order."""
    def read(*names):
        out = git(repo.path, "for-each-ref", "--sort=version:refname", "--format=%(refname)%1f%(objectname)%1f%(*objectname)", *names)
        return [(name, oid, commit or oid) for name, oid, commit in (line.split("\x1f") for line in out.splitlines())]
    if seen is None:
        return read(under)
    if repo.path not in seen:
        seen[repo.path] = read("refs/heads", "refs/hd")
    return [x for x in seen[repo.path] if f"{x[0]}/".startswith(under.rstrip("/") + "/")]


# ---- marks: annotated tags under refs/hd/, which no plain push sends ----

@dataclasses.dataclass(frozen=True)
class Mark:
    oid: str
    commit: str
    data: dict


def read_marks(repo: Repo, prefix: str) -> list:
    """The marks under a ref prefix, oldest first."""
    return [Mark(oid, commit, json.loads(git(repo.path, "cat-file", "tag", oid).split("\n\n", 1)[1])) for _, oid, commit in refs(repo, prefix)]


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


ALONE, RELEASE, PLAYED = "-alone", "-release", "-released"


def passed(repo: Repo, tree: str, what: str = "") -> str:
    """The file that says a tree passed its check (''), its check as a package's head (ALONE) or as a release (RELEASE, then PLAYED), or a replay: a cache, without it that runs again."""
    return os.path.join(store.STATE, "ok", repo.key, tree + what)


def scenarios(plays) -> str:
    """What names the scenarios of a replay in the file of its pass: an edited scenario is another one."""
    return "-" + hashlib.sha1(json.dumps(plays, sort_keys=True).encode()).hexdigest()[:12]


def stands_by(c: Change) -> str:
    """What `passed` calls the check of a head as it is: a release's package, a port's with its scenarios, a PR's package."""
    return PLAYED if c.members and c.repo.releases else ALONE if c.members else f"{ALONE}-{c.criteria_digest}"


def stood(c: Change) -> bool:
    """The head of a PR's package, or a port's (never_lands), passed on its own; a release's was built and played, and its files are kept."""
    return bool(at := tip(c)) and all(map(os.path.exists, (passed(c.repo, git(c.repo.path, "rev-parse", f"{at}^{{tree}}"), stands_by(c)),
                                                           *(os.path.join(assets(c), name) for name in attached(c) if c.members))))


def tag(c: Change) -> str:
    """A release's, which its feature names: release/243.3-v1."""
    return c.feature.removeprefix("release/")


def assets(c: Change) -> str:
    """The folder of what a release attaches."""
    return os.path.join(os.environ.get("HD_EVIDENCE") or os.path.join(ROOT, "evidence"), c.slug, "assets")


def attached(c: Change) -> dict:
    """The name a release attaches each file under: the file of the tree its check left."""
    return {name.format(tag=tag(c)): f for f, name in c.repo.releases}


def numbered(tag: str) -> tuple:
    """A release's place in their order, by its tag <OSRS build>-v<n>: (243, 3, 1). () for any other."""
    m = re.fullmatch(r"(\d+)\.(\d+)-v(\d+)", tag)
    return tuple(map(int, m.groups())) if m else ()


def last_release(cfg: Config, all: dict, c: Change, head: str) -> tuple:
    """(tag, commit) of the release before this one, published or only made; where there is none, the last one its head holds that was named otherwise, or ('', '')."""
    made = {t: t for t in git(c.repo.path, "tag").split()}
    made = {**{tag(p): at for p in packages(cfg, all).values() if p.repo == c.repo and (at := tip(p))}, **made}
    if before := max((t for t in made if () < numbered(t) < numbered(tag(c))), key=numbered, default=""):
        return before, made[before]
    return (git(c.repo.path, "describe", "--tags", "--abbrev=0", "--exclude=[0-9]*", head, ok=(0, 128)),) * 2


@functools.lru_cache(maxsize=None)
def official(repo: Repo, commit: str) -> str:
    """The official build a commit is made from, as the repo's `build` prints it."""
    r = subprocess.run(["sh", "-c", repo.build], cwd=repo.path, capture_output=True, text=True, env={**os.environ, "HD_LIVE": commit})
    if r.returncode or not re.fullmatch(r"\d+\.\d+", r.stdout.strip()):
        raise GitError(f"hd.yaml's `build` of {repo.key} prints no build of {commit[:9]}: {(r.stdout + r.stderr).strip()[-200:]}")
    return r.stdout.strip()


def older(repo: Repo, build: str, live: str) -> bool:
    """That official build is older than the one live is made from."""
    return tuple(map(int, build.split("."))) < tuple(map(int, official(repo, live).split(".")))


def never_lands(c: Change) -> bool:
    """A port to an older official build than live's: its feature names that build's release, which is made of its branch's head. One that landed while that build was live's is none."""
    return (bool(c.repo.build and c.repo.releases and not c.members and numbered(tag(c))) and older(c.repo, tag(c).partition("-")[0], live := live_commit(c.repo))
            and c.slug not in landings(c.repo, live))


def released(c: Change) -> bool:
    """A port that never lands is over once its release is published: `hd publish` leaves the tag here too."""
    return never_lands(c) and bool(git(c.repo.path, "tag", "-l", tag(c)))


def port(all: dict, c: Change):
    """The member whose head a release is made of, or None: it is made of live."""
    return next((all[m] for m in reversed(c.members) if never_lands(all[m])), None)


def waits(cfg: Config, all: dict, c: Change) -> list:
    """The members a package waits for: each to land, or, of one that never does, for its own check to have passed."""
    return [m for m in c.members if not landing(cfg, all[m]) and not (never_lands(all[m]) and next_step(cfg, all, all[m]).kind == "done")]


def definition(cfg: Config, repo: Repo) -> dict:
    """The definition of done of a product, as far as the sources have shown it: id -> {id, kind, source, symbols, of}. One
    committed file a repo, beside the changes; `hd define` is all that writes it."""
    try:
        with open(os.path.join(cfg.changes, "definition", repo.key + ".json")) as f:
            return {u["id"]: u for u in json.load(f)}
    except OSError:
        return {}


@functools.lru_cache(maxsize=None)
def held(repo: Repo, commit: str) -> set:
    """What the code at a commit names, as the repo's `added` command prints it: one read of the tree, nothing built and
    nothing run, kept by commit and by the harness's own."""
    commit = repo.added and commit and git(repo.path, "rev-parse", "-q", "--verify", commit + "^{commit}", ok=(0, 1))
    if not commit:
        return set()
    path = os.path.join(store.STATE, "held", repo.key, commit + "-" + git(store.ROOT, "rev-parse", "--short", "HEAD"))   # read again by a harness that changed
    if not os.path.exists(path):
        r = subprocess.run(["sh", "-c", repo.added], cwd=repo.path, capture_output=True, text=True, env={**os.environ, "HD_LIVE": commit, "HD_ROOT": store.ROOT})
        if r.returncode:
            return set()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path + ".part", "w") as f:
            f.write(r.stdout)
        os.replace(path + ".part", path)
    with open(path) as f:
        return set(f.read().split("\n")) - {""}


def place(repo: Repo, commit: str, unit: dict) -> list:
    """Where a unit's scenarios start: the tile a recording shows its target on, else one the code at the commit puts it on,
    where every spawn of its symbols is in one map square."""
    if unit.get("at"):
        return unit["at"]
    there = sorted(x.split("@")[1] for x in held(repo, commit) if "@" in x and x.split("@")[0] in unit.get("symbols", ()))
    if len({(int(t.split(",")[0]) >> 6, int(t.split(",")[1]) >> 6) for t in there}) != 1:   # nowhere, or NPCs of one name in several places: nothing says which the source is of
        return []
    return [int(n) for n in there[0].split(",")]


GAPS = (("filed", "a change names it: the list says where that stands"),
        ("measure", "live's code handles its option and its scenarios are whole: one replay on live settles it, with no run"),
        ("upstream", "upstream main's code names it and live's does not: it lands with upstream main"),
        ("build", "no code handles its option; its scenarios are whole and start at a known tile: filed, it needs only its code"),
        ("place", "its scenarios are whole and nothing says where it stands: a tile (`--at`), then as above"),
        ("steps", "a run completes its scenarios: a state, another start, or an end no program reads"),
        ("source", "no generator writes its scenarios, or the cache names nothing for it"))


def gap(repo: Repo, unit: dict, live: str, filed=()) -> str:
    """Which of GAPS an undone unit is in, from the definition, the open changes' units and two reads of code."""
    if unit["id"] in filed:
        return "filed"
    ours, theirs = held(repo, live), held(repo, repo.base) if repo.base != repo.live_ref else set()
    names = [*unit.get("symbols", ()), *unit.get("recorded", {})]
    ops = list(unit.get("recorded", {})) or [f"{s}:op{n}" for s in unit.get("symbols", ()) for n in ((1,) if unit["kind"] == "dialogue" else range(1, 6))]
    whole = unit["kind"] == "shop" and bool(unit.get("npc")) or bool(unit.get("ways")) and not unit.get("open")
    if unit["kind"] not in ("dialogue", "shop") or not unit.get("symbols"):
        return "source"
    if not whole:
        return "steps"
    if not place(repo, live, unit):
        return "place"
    if any(o in ours for o in ops):   # a symbol only mentioned (a spawn, a drop table) says nothing of what its option does
        return "measure"
    return "upstream" if any(n in theirs and n not in ours for n in names) else "build"


def holds(repo: Repo, commit: str, symbol: str) -> bool:
    """The code at a commit references the symbol."""
    return symbol in held(repo, commit)


def progress(cfg: Config, all: dict, repo: Repo) -> list:
    """(unit, done) for every unit nothing finer stands for. A unit is done when a change that names it is live, or was
    closed because live already did what its scenarios ask, or when the program that defines it measured it true of the code."""
    units = definition(cfg, repo)
    coarse = {u.get("of") for u in units.values()}
    made = {u for c in all.values() if c.repo.key == repo.key and not c.members and (landing(cfg, c) or (c.closed and result(c).get("passed"))) for u in c.units}
    return [(u, bool(u.get("measured")) or u["id"] in made) for u in units.values() if u["id"] not in coarse]


def added(cfg: Config, c: Change) -> bool:
    """Live's code already references a symbol of a unit the change is to make true, and it has no code yet: only then is a
    replay on live worth its time, to learn whether what is there also does what the criteria ask."""
    live, units = live_commit(c.repo), definition(cfg, c.repo)
    return (not c.members and not tip(c) and not judged(c) and any(x.get("steps") for x in c.criteria)
            and bool(live) and any(holds(c.repo, live, s) for u in c.units for s in units.get(u, {}).get("symbols", ())))


def upstream(cfg: Config, c: Change) -> str:
    """A symbol of the change's units that upstream main's code references and live's does not, where upstream main is not
    on live yet: a read of two trees."""
    live, units = live_commit(c.repo), definition(cfg, c.repo)
    if c.members or c.repo.base == c.repo.live_ref or not git(c.repo.path, "rev-parse", "-q", "--verify", c.repo.base, ok=(0, 1)) or is_ancestor(c.repo, c.repo.base, live):
        return ""
    return next((s for u in c.units for s in units.get(u, {}).get("symbols", ()) if holds(c.repo, c.repo.base, s) and not holds(c.repo, live, s)), "")


def close(c: Change, why: str) -> None:
    """Write `closed` into the change's front matter and commit its folder."""
    front, body = re.match(r"---\n(.*?)\n---\n(.*)", c.read("change.md"), re.S).groups()
    with open(os.path.join(c.dir, "change.md"), "w") as f:
        f.write("---\n" + yaml.safe_dump({**(yaml.safe_load(front) or {}), "closed": why}, sort_keys=False) + "---\n" + body)
    save(c.dir, f"{c.slug}: closed")
    store.sweep()   # its trees' images are named by nothing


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
    return next((commit for _, _, commit in refs(c.repo, f"refs/heads/{c.branch}")), "")


def own_code(all: dict, c: Change) -> list:
    """`<sha> <subject>` of each commit that is code of the change's own: one its branch holds, or held before it was reset, that
    neither its base, live nor a dep holds, but a merge that adds nothing to what it merges. What is live landed on criteria of its own.
    A dep is its branch and its ready mark, which is there still once a landed branch is swept."""
    at = tip(c)
    if not at:
        return []
    held = git(c.repo.path, "log", "-g", "--format=%H", f"refs/heads/{c.branch}", "--").split()
    deps = [all[d] for d in c.deps if d in all and all[d].repo == c.repo]
    others = [c.repo.base, live_commit(c.repo), *(x for d in deps for x in (tip(d), *(m.commit for m in read_marks(d.repo, f"refs/hd/{d.slug}/ready"))))]
    log = lambda *args: [x.split("\x1f", 1) for x in git(c.repo.path, "log", "--format=%x1e%h %s%x1f", *args, *dict.fromkeys([at, *held]), *(f"^{x}" for x in others if x)).split("\x1e")[1:]]
    plain, two = log("--no-merges", "--no-patch"), log("--merges", "--max-parents=2", "--remerge-diff")
    more = log("--min-parents=3", "--cc")   # git makes no merge of three with a conflict, and does not make one again
    two = [x for x in two if re.search(r"(?m)^diff --git .*$(?!\nremerge CONFLICT)", x[1])]   # a file the merge did not leave in conflict
    return [name for name, diff in (*plain, *two, *(x for x in more if x[1].strip()))]


def named(repo: Repo, *revs) -> list:
    """(id, the name a pick keeps: author, author date and subject, `<sha> <subject>`) of each commit but merges, oldest first."""
    return [x.split("\x1f") for x in git(repo.path, "log", "--reverse", "--no-merges", "--format=%H%x1f%ae %at %s%x1f%h %s", *revs).splitlines()]


def there(repo: Repo, sha: str, head: str) -> bool:
    """Applying the commit to the head is clean and changes nothing. What git writes of a conflict can be the head's own tree: its exit code tells."""
    r = subprocess.run(["git", "-C", repo.path, "merge-tree", "--write-tree", f"--merge-base={sha}^", head, sha], capture_output=True, text=True)
    if r.returncode not in (0, 1):   # 1: it conflicts
        raise GitError(f"git merge-tree of {sha} on {head}: {(r.stderr or r.stdout).strip()[-400:]}")
    return r.returncode == 0 and r.stdout.strip() == git(repo.path, "rev-parse", f"{head}^{{tree}}")


@functools.lru_cache(maxsize=None)
def unpicked(repo: Repo, landed: str, head: str) -> tuple:
    """The commits a landing brought to live, but upstream main's, that a head lacks, each as `<sha> <subject>`. A pick has another id, so a
    commit is held where the head's history has its name (a pick keeps it, adapted or not; `amended` keeps it from being another
    patch's), or where applying it changes nothing: to the head, or to the upstream main the head stands on, which holds a squash of it
    whatever the head's own commits did to its lines since."""
    new = named(repo, landed, f"^{landed}^1", f"^{repo.base}", f"^{head}")
    picks = {who for _, who, _ in named(repo, head)} if new else ()
    return tuple(name for sha, who, name in new if who not in picks and not any(there(repo, sha, at) for at in (head, *parts_of(repo, head))))


def amended(cfg: Config, all: dict, c: Change) -> str:
    """The change's commits whose name its package's head has on another patch, or ''. Amending keeps the name, so landed as they are
    they would pass for picked; dated anew they are commits the package lacks."""
    heads = [h for p in packages(cfg, all).values() if c.slug in p.members and not p.repo.releases and (h := tip(p))]   # a release holds no pick
    return ", ".join(dict.fromkeys(name for h in heads for picks in [{who for _, who, _ in named(c.repo, h)}]
                                   for sha, who, name in named(c.repo, tip(c), f"^{c.repo.base}", f"^{c.repo.live_ref}", f"^{h}")
                                   if who in picks and not there(c.repo, sha, h)))


def joint(repo: Repo, head: str, *others) -> str:
    """The commit in a head's history that holds all it holds of upstream main and of these commits, and nothing of its own: what GitHub
    can show the rest from. '' where they were merged each onto its own commits."""
    parts = parts_of(repo, head, *others)
    if len(parts) == 1:
        return parts[0]
    without = [f"^{x}" for x in parts]
    merges = git(repo.path, "rev-list", "--reverse", "--topo-order", "--merges", head, *without).split()
    return next((x for x in merges if all(is_ancestor(repo, p, x) for p in parts) and git(repo.path, "rev-list", "--count", "--no-merges", x, *without) == "0"), "")


def own_commits(c: Change, on: list) -> list:
    """The revisions that are a package's own commits, not those of what it builds on (beneath). Upstream's squash of a PR holds its files
    and not its commits: those are its branch's."""
    head = tip(c)
    return [head, *(f"^{x}" for x in (*parts_of(c.repo, head, *(at for _, at in on)), *(tip(p) for p, _ in on)) if x)]


def unmerged(on: list) -> bool:
    """A PR of those a branch holds (beneath) is not merged yet."""
    return any(not (pull(p) or {}).get("merged_at") for p, _ in on)


def apart(c: Change, on: list) -> str:
    """Why GitHub cannot show a package's own changes alone, or ''. While a PR beneath is open they are shown from one commit; once all
    are merged the PR's whole diff is they, but for what a base had and its squash has not, which a merge of main keeps."""
    head, ats = tip(c), [at for _, at in on]
    if not on:
        return ""
    if unmerged(on):
        return "" if joint(c.repo, head, *ats) else f"one commit that holds {' and '.join(x[:9] for x in parts_of(c.repo, head, *ats))} and nothing of its own (git merge them in a worktree at the first, then git merge that)"
    main = told_from(c.repo, head, *ats)
    names = lambda *args: set(git(c.repo.path, *args, "--name-only", "--no-renames").splitlines()) - {""}
    stray = names("diff", main, head) - names("log", "--format=", "--no-merges", *own_commits(c, on))
    return f"upstream main's {', '.join(sorted(stray))}, which no commit of its own changes (git checkout {main[:9]} -- each, and commit)" if stray else ""


def lacks(cfg: Config, all: dict, c: Change) -> str:
    """What a package's head lacks of its landed members and of the PRs it builds on, or of a diff that is its own (apart), or ''. A new head
    of an open PR beneath is taken with what else it lacks, never alone by a head that is published (keeps)."""
    head = tip(c)
    if c.repo.releases:
        made_of = port(all, c)
        return ", ".join(m for m in c.members if not head or not (head == tip(made_of) if all[m] == made_of else is_ancestor(c.repo, tip(all[m]), head) if never_lands(all[m]) else m in landings(c.repo, head)))
    picks = {m: unpicked(c.repo, sha, head) for m in c.members if head and (sha := landing(cfg, all[m]))}
    left = [f"{m} ({', '.join(names)})" for m, names in picks.items() if names]
    on = beneath(cfg, all, c) if head else []
    behind = [(p, at) for p, at in on if not is_ancestor(c.repo, at, head)]
    if behind and not left and not any((pull(p) or {}).get("merged_at") for p, _ in behind) and keeps(cfg, all, c):
        behind = []
    return "; ".join(left + ([f"{p.feature} at {at[:9]} (git merge)" for p, at in behind] or [x for x in [apart(c, on)] if x]))


def keeps(cfg: Config, all: dict, c: Change) -> bool:
    """A package's PR is open at its head, and upstream main asks nothing of that head: no conflict, no number given to another name, no red
    check. It then waits for the merge of the PR beneath: upstream's squash makes it take main in after that, whatever it took before."""
    import publish   # it imports this module
    pr, head = pull(c) or {}, tip(c)
    return (pr.get("state") == "open" and pr["head"] == head
            and "\n" not in git(c.repo.path, "merge-tree", "--write-tree", "--name-only", "--no-messages", c.repo.base, head, ok=(0, 1))   # the tree, then each file in conflict
            and not (c.repo.gamevals and lost(cfg, all, c))
            and not any(publish.red(x) for x in publish.checks(c.repo.upstream, head) or ()))


def lost(cfg: Config, all: dict, c: Change) -> list:
    """The numbers of a package's own gamevals that upstream main gives to other names by now."""
    import ids   # it imports this module
    return ids.lost(c.repo, tip(c), [at for _, at in beneath(cfg, all, c)])


def parts_of(repo: Repo, head: str, *others) -> list:
    """What a head holds of upstream main and of these commits: the fewest commits that say it, none in another."""
    at = {x for other in (repo.base, *others) if other for x in git(repo.path, "merge-base", "--all", other, head, ok=(0, 1, 128)).split()}   # 128: a commit this clone does not have
    return git(repo.path, "merge-base", "--independent", *sorted(at)).split() if at else [repo.base]


def told_from(repo: Repo, head: str, *others) -> str:
    """The commit a head's own lines and files are told from: parts_of, merged by git where they are several. Where those conflict, what
    the head made of it is its own. The same parts give the same commit."""
    one, *rest = parts_of(repo, head, *others)
    for other in rest:
        tree = git(repo.path, "merge-tree", "--write-tree", one, other, ok=(0, 1)).split("\n")[0]
        one = git(repo.path, "commit-tree", tree, "-p", one, "-p", other, "-m", "What a head builds on", GIT_AUTHOR_DATE="@0 +0000", GIT_COMMITTER_DATE="@0 +0000")
    return one


def start(c: Change) -> str:
    """Where the change's branch starts: at the commit of upstream main that live holds, so its landing brings no other; a package's,
    which lands nowhere, at upstream main itself, or at the PR it builds on (beneath)."""
    if c.members or c.repo.base == c.repo.live_ref:
        return c.repo.base
    return git(c.repo.path, "merge-base", c.repo.base, c.repo.live_ref, ok=(0, 1, 128)) or c.repo.base   # 128: a ref this clone does not have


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


def checks(slug: str) -> set:
    """What land.py --check names the worktree, and so the phone, of that change; a library's server is checked under the second."""
    return {f"check-{slug}", *("check-" + f"{r.key}-{slug}"[:80] for r in config().repos.values() if r.locked_in)}


def running(repo: Repo) -> str:
    """The commit the repo's deployment reports, or '' when nothing answers; words after it say what else of it is not what a deploy
    would make now, and it is due."""
    r = subprocess.run(repo.running, shell=True, cwd=ROOT, capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def news(repo: Repo) -> str:
    """What the repo's `news` has to make a change of, '' for nothing."""
    r = subprocess.run(f"{repo.news} --due", shell=True, cwd=ROOT, capture_output=True, text=True, env={**os.environ, "HD_ROOT": ROOT, "HD_CONFIG": CONFIG})
    return " ".join(r.stdout.split()) if not r.returncode else f"it failed: {(r.stderr.strip().splitlines() or ['no answer'])[-1]}"


# ---- the next step ----

@dataclasses.dataclass(frozen=True)
class Step:
    kind: str        # done | wait | run | premise | check | land | card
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
        if never_lands(dep):
            made = next(p for p in packages(cfg, all).values() if d in p.members)
            if not (v := current_verdict(made)) or not v.data["ok"] or v.commit != tip(dep):
                return f"the release of dep {d} has not passed its judge"
            continue
        sha = landing(cfg, dep)
        if not sha:
            return f"dep {d} has not landed"
        if dep.repo.server and not c.repo.server:   # only the test server reaches a client
            server = cfg.repos[dep.repo.locked_in] if dep.repo.locked_in else dep.repo
            now = running(server).partition(" ")[0]
            held = lock(server, now).get(dep.repo.key, "") if now and dep.repo.locked_in else now
            if not held or not is_ancestor(dep.repo, sha, held):
                return f"dep {d} is not on the test server yet"
    return ""


@functools.lru_cache(maxsize=None)   # many packages build on one: asked once a list
def pull(p: Change) -> dict | None:
    """The package's PR as GitHub has it: {} when there is none, None when GitHub did not answer."""
    import publish   # it reads GitHub, and imports this module
    return publish.pr_of(p)


def stands(pr: dict) -> bool:
    """The PR is open or was merged: it is there to be named."""
    return bool(pr) and bool(pr["state"] == "open" or pr["merged_at"])


def builds_on(all: dict, c: Change) -> set:
    """The other features a package's members depend on, each with the repo of the change they need: of a replaced feature,
    those that take its place."""
    deps = [all[d] for m in c.members for d in all[m].deps if d in all and not all[d].closed and all[d].feature]
    return {(f, d.repo.key) for d in deps for f in d.replaced or (d.feature,) if f != c.feature}


def bases(cfg: Config, all: dict, c: Change) -> list:
    """(package, its PR) of each feature a PR's package builds on. None for a release, which is built on live, and none once its own PR is merged."""
    on = builds_on(all, c) if c.members and not c.repo.releases else set()
    out = [(p, pull(p)) for p in packages(cfg, all).values() if (p.feature, p.repo.key) in on and not p.repo.releases] if on else []
    return [] if out and (pull(c) or {}).get("merged_at") else out


def beneath(cfg: Config, all: dict, c: Change) -> list:
    """(package, the commit of it) a package's branch holds under its own: the head of a feature it builds on in its repo, or what upstream
    main merged that as."""
    return [(p, at) for p, pr in bases(cfg, all, c) if p.repo == c.repo and (at := pr["merge"] if pr and pr.get("merged_at") else tip(p))]


def unopened(cfg: Config, all: dict, c: Change) -> str:
    """Why a PR's package waits for one it builds on: that PR is neither open at the head its package has now nor merged. So no commit of
    another PR is in it that GitHub does not show there."""
    for p, pr in bases(cfg, all, c):
        if pr is None:
            why = "GitHub did not answer"
        elif pr.get("merged_at"):
            why = "" if is_ancestor(p.repo, pr["merge"], p.repo.base) else f"its PR #{pr['number']} is merged, and {p.repo.base} was not fetched since"
        elif not stands(pr):
            why = "it has no open PR"
        elif pr["head"] != (at := tip(p)):
            why = f"its PR #{pr['number']} is at {pr['head'][:7]}, its package at {at[:7]}"
        else:   # what a member of this one needs is in that PR, not only on live
            need = [d for d in p.members if any(d in all[m].deps for m in c.members) and (sha := landing(cfg, all[d])) and unpicked(p.repo, sha, at)]
            why = f"its package lacks {', '.join(need)}" if need else ""
        if why:
            return f"members build on {p.feature}: {why}"
    return ""


def depends(cfg: Config, all: dict, c: Change) -> str:
    """The open PRs a PR builds on: the nearest, those no other of them builds on. '' where none is open."""
    every = {(p.feature, p.repo.key): p for p in packages(cfg, all).values()}

    def under(p, seen):
        for k in builds_on(all, p) - seen:
            seen.add(k)
            if k in every:
                under(every[k], seen)
        return seen
    on = [(p, pr) for p, pr in bases(cfg, all, c) if pr and pr["state"] == "open"]
    near = [(p, pr) for p, pr in on if not any((p.feature, p.repo.key) in under(q, set()) for q, _ in on if q != p)]
    return ", ".join(("" if p.repo == c.repo else p.repo.upstream) + "#" + str(pr["number"]) for p, pr in near)


def judged(c) -> list:
    """The criteria no program decides: those with neither steps to replay nor paths the landing holds the change to, nor a case they say does not apply."""
    return [x["id"] for x in c.criteria if not any(x.get(k) for k in ("steps", "paths", "without"))]


def parts(cfg: Config, all: dict, feature: str) -> list:
    """The feature's packages, one a repo."""
    return [p for p in packages(cfg, all).values() if p.feature == feature]


def unreplaced(cfg: Config, all: dict, c: Change) -> str:
    """Why a replaced PR cannot be closed yet: a feature that takes its place and builds on no other that does has a PR
    neither open nor merged. Where each builds on another, none is first and all are waited for."""
    named = {f: parts(cfg, all, f) for f in c.replaced}
    first = [f for f, ps in named.items() if not any(on in named for p in ps for on, _ in builds_on(all, p))] or list(named)
    prs = {f: [pull(p) for p in named[f]] for f in first}
    if silent := [f for f in first if None in prs[f]]:
        return f"the PR of {', '.join(silent)}: GitHub did not answer"
    left = [f for f in first if not prs[f] or any(not stands(pr) for pr in prs[f])]
    return f"no open PR yet of {', '.join(left)}" if left else ""


def question(c) -> str:
    """The open question of a change that is not closed, landed or not: whoever asked it waits for the answer."""
    return "" if c.closed else next((a["text"] for a in c.asks if not a.get("answer")), "")


def next_step(cfg: Config, all: dict, c: Change) -> Step:
    asked = (q := question(c)) and f"ask: {q}"
    if c.closed or (not c.members and landing(cfg, c)):   # landed is done, whatever is asked of it since: `hd` lists the question by itself (question)
        return Step("done", c.closed or asked)
    if c.replaced and not c.members:
        return Step("done", f"replaced by {', '.join(c.replaced)}")
    if asked:   # before all else it waits for: someone can act on it now, and its run may be waiting
        return Step("wait", asked)
    if c.members and not c.replaced and (left := waits(cfg, all, c)):
        return Step("wait", "members not landed: " + ", ".join(m + ", which its release is made of: not checked yet" * never_lands(all[m]) for m in left))
    if why := c.hold and f"held: {c.hold}" or unmet(cfg, all, c):
        return Step("wait", why)
    if c.replaced:   # nothing to build or judge: its card is the comment, written from the parts, and the close
        why = unreplaced(cfg, all, c)
        return Step("wait", why) if why else Step("card", f"replaced by {', '.join(c.replaced)}")
    if c.members and (why := unopened(cfg, all, c)):
        return Step("wait", why)
    if not c.members and not agreed(c):   # written first, from the sources, by the run that then builds to them
        return Step("run", "no criteria: they come first", "dev", "code")
    at, r = tip(c), ready(c)
    if added(cfg, c):   # live holds its unit: does it also do what the criteria ask? Played once, never again as live moves
        res = result(c)
        if not res:
            return Step("premise", f"live already holds {', '.join(c.units)}: its scenarios are played there before any code")
        if res["passed"]:
            return Step("wait", f"its scenarios pass on live {res['commit'][:7]} with no code: nothing to build. Close it, or criteria that show what is missing")
    if not at and (theirs := upstream(cfg, c)):   # nothing is built that upstream main already has: it lands first, with no run
        return Step("wait", f"upstream main already names {theirs}: `land.py --from {c.repo.base}` lands it, then its scenarios are played there")
    if c.members and c.repo.releases:
        if (pull(c) or {}).get("merged_at"):
            return Step("done", f"{tag(c)} is released")
        if not at or not r or r.commit != at or lacks(cfg, all, c):
            return Step("check", f"{tag(c)} is due: made of {made_of.slug if (made_of := port(all, c)) else 'live'}, built and played, its notes written")
    if not at or not r or r.commit != at:
        return Step("run", f"{c.branch} is not marked ready" if at else "no code", "dev", "code")
    if left := lacks(cfg, all, c):   # a member landed, or what it builds on moved, since the mark: no build, judge or card of a head without it
        return Step("run", f"{at[:7]} lacks {left}", "dev", "code")
    if c.members and c.repo.gamevals and (gone := lost(cfg, all, c)):   # its PR's own check says it only when it runs again
        return Step("run", f"{at[:7]}: upstream main now gives its numbers to other names: {', '.join(gone)}. `hd ready` moves them", "dev", "code")
    v, alone = current_verdict(c), never_lands(c)
    if (c.members or alone) and not (v and not v.data["ok"]) and not stood(c):   # before its judge, who reads its texts by it
        return Step("check", f"ready at {at[:7]}: " + ("that head never lands, and is not built and played as it is" if alone else "its files are not built and played" if c.repo.releases else "that head has not passed alone on upstream main"))
    if alone and (v and v.data["ok"] or not v and not judged(c)):
        return Step("done", f"{tag(c)} is made of it: live has a newer official build")
    if not c.members and (why := edited(c)):
        return Step("run", why, "dev", "code")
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


def turn(cfg: Config, all: dict, slugs, lands: bool) -> str:
    """Where what is done for these changes stands among all that waits on this machine (room.queue), as text that sorts: their best tier, as
    `order` has it, a landing first, then one that something open waits for, then the one that began first. What is for no change is of the middle tier."""
    both = {**packages(cfg, all), **all}
    waited = {s for c in both.values() if not c.closed for s in (*c.deps, *c.members)}
    tier = min((t for t, c in order(both) if c.slug in slugs), default="P2")
    return f"{tier} {int(not lands)} {int(not waited & set(slugs))} {time.time_ns()}"
