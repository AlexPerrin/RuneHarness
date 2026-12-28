"""Custom ids on a server merge (docs/ARCHITECTURE.md "Custom ids"): our side of a clash gets a free id from upstream's own
fix_gameval_conflicts.py. Saves key varps, inventories and items by name
(GamePersistenceRscmKeys), so a moved id loses nothing."""
import importlib.util
import os
import subprocess
import tempfile
from pathlib import Path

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


def names_at(repo_path: str, ref: str, tool) -> set:
    """(table, name) of every id authored at a ref: each place the tool reads, exported and read by the tool itself."""
    with tempfile.TemporaryDirectory() as d:
        files = subprocess.run(["git", "-C", repo_path, "ls-tree", "-r", "-z", "--name-only", ref, "content", "api", ".data/gamevals"], capture_output=True, text=True, check=True).stdout
        files = [f for f in files.split("\0") if f.endswith(("/gamevals.toml", ".rscm"))]
        if files:
            tar = subprocess.run(["git", "-C", repo_path, "archive", ref, *files], capture_output=True, check=True).stdout
            subprocess.run(["tar", "-x", "-C", d], input=tar, check=True)
        return set(tool.collect_entries(Path(d)))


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


def union(w: str, path: str) -> None:
    """A gamevals file both sides changed: ours, with what theirs added to each section and without what it removed. An id
    both took is renumber()'s."""
    def side(n):
        sections = {}   # header -> its lines
        here = sections.setdefault("", [])
        for line in subprocess.run(["git", "-C", w, "show", f":{n}:{path}"], capture_output=True, text=True).stdout.splitlines():
            if line.strip().startswith("["):
                here = sections.setdefault(line.strip(), [])
            elif line.strip():
                here.append(line)
        return sections
    base, ours, theirs = side(1), side(2), side(3)
    for h, lines in theirs.items():
        was, mine = base.get(h, []), ours.setdefault(h, [])
        mine[:] = [x for x in mine if x in lines or x not in was] + [x for x in lines if x not in was and x not in mine]
    (Path(w) / path).write_text("\n\n".join("\n".join([h, *ls] if h else ls) for h, ls in ours.items() if ls) + "\n")
    subprocess.run(["git", "-C", w, "add", "--", path], check=True)


def is_ids(path: str) -> bool:
    return path.endswith(("/gamevals.toml", ".rscm"))


def renumber(repo, w: str, live: str, CouldNotRun) -> dict:
    """Number the merged worktree's custom ids: a clashing one moves, one written -1 gets its first. Returns
    {(table, name): (old, new)}."""
    root, tool = Path(w), upstream_tool(w)
    entries = tool.collect_entries(root)
    upstream = names_at(repo.path, repo.base, tool)
    move = losers(entries, tool.preferred_value, upstream, names_at(repo.path, live, tool))
    move += [k for k in sorted(entries) if tool.preferred_value(entries[k]) == -1 and k not in upstream]
    if not move:
        return {}
    if not (root / MANIFEST).is_file():
        raise CouldNotRun(f"{MANIFEST} is missing in {w}: :or-cache:freshCache writes it")
    old = {k: tool.preferred_value(entries[k]) for k in move}
    tool.apply_plan(root, entries, {k: (old[k], -1, "clash") for k in move}, write=True)
    cleared = tool.collect_entries(root)
    plan, reserved = {}, tool.load_max_ids(root)
    for table in {t for t, _ in move}:   # the tool numbers down from one MAX_ID, so each table is planned under its own
        tool.MAX_ID = limit(table)
        plan |= {k: p for k, p in tool.plan_reassignments({k: v for k, v in cleared.items() if k[0] == table}, reserved).items() if k in old}
    tool.apply_plan(root, cleared, plan, write=True)
    return {k: (old[k], plan[k][1]) for k in move}
