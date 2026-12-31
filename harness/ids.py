"""Custom ids (docs/ARCHITECTURE.md "Custom ids"): on a server merge our side of a clash moves, and a package moves its own. What is
picked is place()'s; the files are read and written by upstream's own fix_gameval_conflicts.py. Saves key varps, inventories and
items by name (GamePersistenceRscmKeys), so a moved id loses nothing."""
import functools
import hashlib
import importlib.util
import os
import subprocess
import tempfile
from pathlib import Path

import publish
from facts import GitError, git, parts_of

LIMIT = 65534   # the client reads 65535 as none
LIMITS = {"area": 32766}   # the engine's AreaIndex keeps an area id + 1 in a signed short
RESERVED = {"models": 63999}   # the cache's own of a table that has them nearly everywhere and is not in max-ids.toml: 63175 models at revision 243
SCRIPT = "tools/scripts/fix_gameval_conflicts.py"
MANIFEST = ".data/gamevals-binary/max-ids.toml"


def upstream_tool(root: str):
    spec = importlib.util.spec_from_file_location("fix_gameval_conflicts", os.path.join(root, SCRIPT))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def limit(table: str) -> int:
    return LIMITS.get(table, LIMIT)


@functools.lru_cache(maxsize=None)
def mains_tool(repo):
    """The tool as upstream main has it, with no worktree: what reads every commit, for a stranger's PR may hold another, and that is not run."""
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / SCRIPT).parent.mkdir(parents=True)
        (Path(d) / SCRIPT).write_text(git(repo.path, "show", f"{repo.base}:{SCRIPT}") + "\n")
        return upstream_tool(d)


def place(table: str, name: str, reserved: dict, taken=()) -> int:
    """The number a name of ours gets: the first free one of a row that its name alone gives, so the same wherever it is free. It is in
    the middle half of what the cache leaves free in the table. Everyone else counts down from the top (upstream's tool gives the
    highest free number), so they would have to fill a quarter of the table to reach it: of some 48000 free numbers they hold a few
    hundred. The cache's own grow from below, and have the lowest quarter to grow into."""
    low, high = {**RESERVED, **reserved}.get(table, -1), limit(table)
    quarter = (high - low) // 4
    middle = range(low + quarter + 1, high - quarter + 1)
    if all(n in taken for n in middle):
        raise SystemExit(f"no free number for {table}.{name} in {middle.start}..{middle.stop - 1}")
    n = turn = -1
    while n not in middle or n in taken:
        turn += 1
        n = int.from_bytes(hashlib.sha256(f"{table}.{name}/{turn}".encode()).digest()[:2], "big")
    return n


def names_at(repo_path: str, ref: str, tool) -> dict:
    """(table, name) -> its entry, of every id authored at a ref: each place the tool reads, exported and read by the tool itself."""
    with tempfile.TemporaryDirectory() as d:
        files = subprocess.run(["git", "-C", repo_path, "ls-tree", "-r", "-z", "--name-only", ref, "content", "api", ".data/gamevals"], capture_output=True, text=True, check=True).stdout
        files = [f for f in files.split("\0") if f.endswith(("/gamevals.toml", ".rscm"))]
        if files:
            tar = subprocess.run(["git", "-C", repo_path, "archive", ref, *files], capture_output=True, check=True).stdout
            subprocess.run(["tar", "-x", "-C", d], input=tar, check=True)
        return tool.collect_entries(Path(d))


def losers(entries: dict, value, upstream: set, live: set) -> list:
    """The names that must move: past its table's limit, or sharing an id with a name that has the better claim to it: upstream's,
    then live's, then the first by name."""
    claims, out = {}, []
    rank = lambda k: (0 if k in upstream else 1 if k in live else 2, k)
    for k in sorted(entries, key=rank):
        v = value(entries[k])
        if v == -1:
            continue
        if v > limit(k[0]) or (k[0], v) in claims:
            if k not in upstream:
                out.append(k)
        else:
            claims[(k[0], v)] = k
    return out


def lines(path: str, text: str) -> list:
    """(section, name, line) of each line of a gamevals file. A section's header has no name, a comment is its own, and an .rscm has
    no sections: its [proc,x]=1 is a name."""
    out, section = [], ""
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("[") and not path.endswith(".rscm"):
            section = s
            out.append((section, "", s))
        elif s:
            out.append((section, s if s.startswith("#") else s.split("=")[0].strip(), line))
    return out


def twice(w: str, path: str) -> bool:
    """A merged file with a name or a section in it twice, which git does by itself when each side adds it at another place."""
    keys = [(section, name) for section, name, _ in lines(path, (Path(w) / path).read_text()) if not name.startswith("#")]
    return len(set(keys)) < len(keys)


def union(w: str, path: str, sides=(":1", ":2", ":3")) -> None:
    """A gamevals file both sides changed (base, live, the branch: a merge's stages or commits), merged by name: a name only one
    side changed is as that side has it, and one both did is live's line, whose number is in use. An id two names took is
    renumber()'s."""
    def side(at):
        sections = {"": {}}   # header -> name -> its line
        for section, name, line in lines(path, subprocess.run(["git", "-C", w, "show", f"{at}:{path}"], capture_output=True, text=True).stdout):
            here = sections.setdefault(section, {})
            if name:
                here[name] = line
        return sections
    base, ours, theirs = map(side, sides)
    out = []
    for h in {**ours, **theirs}:
        was, mine, new = (s.get(h, {}) for s in (base, ours, theirs))
        kept = []
        for name in {**mine, **new}:
            b, o, t = was.get(name), mine.get(name), new.get(name)
            if line := t if o == b or (o is None and t != b) else o:
                kept.append(line)
        if kept:
            out.append("\n".join([h, *kept] if h else kept))
    (Path(w) / path).write_text("\n\n".join(out) + "\n")
    subprocess.run(["git", "-C", w, "add", "--", path], check=True)


def is_ids(path: str) -> bool:
    return path.endswith(("/gamevals.toml", ".rscm"))


def held_of_main(repo, w: str) -> str:
    """The newest commit of upstream main that a worktree holds, what is merged there and not yet committed with it."""
    merging = git(w, "rev-parse", "-q", "--verify", "MERGE_HEAD", ok=(0, 1))
    return git(w, "merge-base", repo.base, "HEAD", *merging.split())   # of several: with a merge of them all


def renumber(repo, w: str, live: str, CouldNotRun) -> dict:
    """Number the merged worktree's custom ids: a clashing one moves, one written -1 gets its first. Upstream main is read as the
    worktree holds it, never at its tip, which moves: the same merge is the same tree. Returns {(table, name): (old, new)}."""
    root, tool = Path(w), upstream_tool(w)
    entries = tool.collect_entries(root)
    value, main = tool.preferred_value, {k: tool.preferred_value(e) for k, e in names_at(repo.path, held_of_main(repo, w), tool).items()}
    upstream = {k for k in entries if k in main and value(entries[k]) == main[k]}   # its claim is to the number it gave
    move = losers(entries, value, upstream, names_at(repo.path, live, tool))
    move += [k for k in sorted(entries) if value(entries[k]) == -1 and k not in upstream]
    held = {k: value(e) for k, e in entries.items() if k not in move}
    plan = {k: (v, v, "a name in two files") for k, v in held.items() if v != -1 and any(x[2] != v for x in entries[k])}   # main's file and live's
    if move:
        if not (root / MANIFEST).is_file():
            raise CouldNotRun(f"{MANIFEST} is missing in {w}: :or-cache:freshCache writes it")
        reserved, taken = tool.load_max_ids(root), {}
        for (table, _), v in [*main.items(), *held.items()]:   # main's too, where a name has live's
            taken.setdefault(table, set()).add(v)
        kept = {(table, v) for (table, _), v in held.items()}
        for k in move:
            merged = main.get(k, -1)   # a name of ours that main has too takes the number it has there
            new = merged if 0 <= merged <= limit(k[0]) and (k[0], merged) not in kept else place(*k, reserved, taken.get(k[0], ()))
            taken.setdefault(k[0], set()).add(new)
            plan[k] = (value(entries[k]), new, "clash")
    tool.apply_plan(root, entries, plan, write=True)
    return {k: plan[k][:2] for k in move}


@functools.lru_cache(maxsize=None)
def numbers(repo, commit: str) -> dict:
    """(table, name) -> its number at a commit."""
    tool = mains_tool(repo)
    return {k: tool.preferred_value(e) for k, e in names_at(repo.path, commit, tool).items()}


def numbers_of(repo, head: str, beneath) -> tuple:
    """(what a package's head gives, what upstream main gives, what each part it builds on gives, the names it adds itself)."""
    at = lambda ref: numbers(repo, git(repo.path, "rev-parse", f"{ref}^{{commit}}"))
    there, main, parts = at(head), at(repo.base), [at(x) for x in parts_of(repo, head, *beneath)]
    return there, main, parts, sorted(k for k in there if k not in main and not any(k in p for p in parts))


def lost(repo, head: str, beneath=()) -> list:
    """The numbers of the names a package adds itself that upstream main gives to another name, as text."""
    there, main, _, own = numbers_of(repo, head, beneath)
    taken = {(table, v): name for (table, name), v in main.items() if v != -1}
    return [f"{t}.{n} {there[t, n]} ({taken[t, there[t, n]]})" for t, n in own if (t, there[t, n]) in taken]


def open_prs(repo, but: str) -> tuple:
    """The names upstream's open PRs add, but that of our branch `but`: ({number: (table, name) -> number}, what could not be read)."""
    prs, page = [], 0
    while page == 0 or len(got) == 100:
        page += 1
        got = publish.gh(f"repos/{repo.upstream}/pulls?state=open&per_page=100&page={page}")
        if got is None:
            return {}, ["upstream's open PRs: GitHub did not answer"]
        prs += got
    out, unread = {}, []
    for pr in prs:
        head = pr["head"]
        if head.get("ref") == but and pr["user"]["login"] == publish.OWNER:
            continue
        try:
            if subprocess.run(["git", "-C", repo.path, "cat-file", "-e", head["sha"] + "^{commit}"], capture_output=True).returncode:
                git(repo.path, "fetch", "-q", "--no-tags", "--no-write-fetch-head", repo.base.split("/")[2], f"refs/pull/{pr['number']}/head")
            started = git(repo.path, "merge-base", repo.base, head["sha"])
            if any(is_ids(f) for f in git(repo.path, "diff", "--name-only", started, head["sha"]).splitlines()):
                before = numbers(repo, started)
                out[pr["number"]] = {k: v for k, v in numbers(repo, head["sha"]).items() if k not in before}
        except (GitError, subprocess.CalledProcessError, OSError, ValueError):   # one the tool cannot read says nothing
            unread.append(f"#{pr['number']}")
    return out, unread


def settle(repo, slug: str, branch: str, beneath=()) -> tuple:
    """Number what a package adds itself, and commit it on its branch, in the branch's worktree. A name's number stays while no other name
    has it in upstream main, in what the package builds on (beneath) or in an open PR, and it is one upstream's tool leaves alone. A name it
    does not add is as the one that adds it has it. Returns ({(table, name): (old, new, why)}, the PRs that could not be read)."""
    trees = subprocess.run(["git", "-C", repo.path, "worktree", "list", "--porcelain"], capture_output=True, text=True, check=True).stdout.split("\n\n")
    w = next((t.split("\n")[0].removeprefix("worktree ") for t in trees if f"branch refs/heads/{branch}" in t.split("\n")), "")
    if not w:
        w = os.path.join(repo.path, ".worktrees", slug)
        git(repo.path, "worktree", "add", "-q", w, branch)
    tool = upstream_tool(w)
    there, main, parts, own = numbers_of(repo, f"refs/heads/{branch}", beneath)
    prs, unread = open_prs(repo, branch) if own else ({}, [])
    names = {}   # (table, number) -> name -> who gives it
    for who, given in [("upstream main", main), *(("what it builds on", p) for p in parts), *((f"#{n}", pr) for n, pr in prs.items())]:
        for (table, name), v in given.items():
            names.setdefault((table, v), {}).setdefault(name, who)
    plan, move = {}, []
    for k, v in there.items():
        if k in own:
            continue
        given = [p[k] for p in parts if k in p] or [main[k]]   # one it adds as main has it by now is main's
        if v not in given and given[-1] != -1:
            plan[k] = (v, given[-1], "it is not this package's to number")
    reserved = tool.load_max_ids(Path(w)) if own else {}
    for table, name in own:
        v = there[table, name]
        other = next(((n, who) for n, who in names.get((table, v), {}).items() if n != name), None)
        if why := "new" if v == -1 else f"{other[1]} gives it to {other[0]}" if other else "the cache's own" if v <= reserved.get(table, -1) else "past the limit" if v > limit(table) else "":
            move.append((table, name, v, why))
        else:
            names.setdefault((table, v), {})[name] = "this package"
    for table, name, v, why in move:
        new = place(table, name, reserved, {n for (t, n), who in names.items() if t == table and set(who) != {name}})
        names.setdefault((table, new), {})[name] = "this package"
        plan[table, name] = (v, new, why)
    if plan:
        if git(w, "status", "--porcelain"):
            raise SystemExit(f"{w} holds what is not committed: commit it or take it out, its new names are numbered there")
        tool.apply_plan(Path(w), tool.collect_entries(Path(w)), plan, write=True)
        git(w, "commit", "-q", "-a", "--no-verify", "-m", "feat: number the new gamevals")
    return plan, unread
