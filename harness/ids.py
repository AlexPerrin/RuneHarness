"""Custom ids on a server merge (docs/ARCHITECTURE.md "Custom ids"): our side of a clash gets a free id from upstream's own
fix_gameval_conflicts.py. Saves key varps, inventories and items by name
(GamePersistenceRscmKeys), so a moved id loses nothing."""
import importlib.util
import os
import subprocess
import tempfile
from pathlib import Path

from facts import git, parts_of

LIMIT = 65534   # the client reads 65535 as none
LIMITS = {"area": 32766}   # the engine's AreaIndex keeps an area id + 1 in a signed short
SCRIPT = "tools/scripts/fix_gameval_conflicts.py"
MANIFEST = ".data/gamevals-binary/max-ids.toml"


def upstream_tool(root: str):
    spec = importlib.util.spec_from_file_location("fix_gameval_conflicts", os.path.join(root, SCRIPT))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def limit(table: str) -> int:
    return LIMITS.get(table, LIMIT)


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


def renumber(repo, w: str, live: str, CouldNotRun) -> dict:
    """Number the merged worktree's custom ids: a clashing one moves, one written -1 gets its first. Returns
    {(table, name): (old, new)}."""
    root, tool = Path(w), upstream_tool(w)
    entries = tool.collect_entries(root)
    value, main = tool.preferred_value, names_at(repo.path, repo.base, tool)
    upstream = {k for k in entries if k in main and value(entries[k]) == value(main[k])}   # its claim is to the number it gave
    move = losers(entries, value, upstream, names_at(repo.path, live, tool))
    move += [k for k in sorted(entries) if value(entries[k]) == -1 and k not in upstream]
    if not move:
        return {}
    if not (root / MANIFEST).is_file():
        raise CouldNotRun(f"{MANIFEST} is missing in {w}: :or-cache:freshCache writes it")
    old = {k: value(entries[k]) for k in move}
    tool.apply_plan(root, entries, {k: (old[k], -1, "clash") for k in move}, write=True)
    cleared = tool.collect_entries(root)
    plan, reserved = {}, tool.load_max_ids(root)
    for table in {t for t, _ in move}:   # the tool numbers down from one MAX_ID, so each table is planned under its own
        tool.MAX_ID = limit(table)
        plan |= {k: p for k, p in tool.plan_reassignments({k: v for k, v in cleared.items() if k[0] == table}, reserved).items() if k in old}
    tool.apply_plan(root, cleared, plan, write=True)
    return {k: (old[k], plan[k][1]) for k in move}


def as_live(repo, slug: str, branch: str, live: str, beneath=()) -> dict:
    """Commit live's numbers on a package's branch, in the branch's worktree, for the names it adds to upstream main and
    the commits it builds on (beneath) or numbers otherwise. Returns {(table, name): (old, new)}, {} when it holds them already."""
    trees = subprocess.run(["git", "-C", repo.path, "worktree", "list", "--porcelain"], capture_output=True, text=True, check=True).stdout.split("\n\n")
    w = next((t.split("\n")[0].removeprefix("worktree ") for t in trees if f"branch refs/heads/{branch}" in t.split("\n")), "")
    if not w:
        w = os.path.join(repo.path, ".worktrees", slug)
        git(repo.path, "worktree", "add", "-q", w, branch)
    tool = upstream_tool(w)
    numbers = lambda ref: {k: tool.preferred_value(e) for k, e in names_at(repo.path, ref, tool).items()}
    head, main, there, *started = map(numbers, (branch, repo.base, live, *parts_of(repo, branch, *beneath)))
    ours = {k: there[k] for k, v in head.items() if all(s.get(k) != v for s in started) and there.get(k, -1) != -1}
    taken = {(table, v): name for (table, name), v in main.items()}
    if clash := [f"{t}.{n} {new}, which upstream main gives {taken[t, new]}" for (t, n), new in sorted(ours.items()) if taken.get((t, new), n) != n]:
        raise SystemExit(f"live has {'; '.join(clash)}: land.py --from {repo.base} --repo {repo.key} moves live's first. Where a change lands that, hd ask {slug} with the effect `dep <change>` waits for it")
    plan = {k: (head[k], new, "live") for k, new in ours.items() if head[k] != new}
    if not plan:
        return {}
    if git(w, "status", "--porcelain"):
        raise SystemExit(f"{w} holds what is not committed: commit it or take it out, its new names are numbered there")
    tool.apply_plan(Path(w), tool.collect_entries(Path(w)), plan, write=True)
    git(w, "commit", "-q", "-a", "--no-verify", "-m", "feat: number the new gamevals")
    return {k: (old, new) for k, (old, new, _) in plan.items()}
