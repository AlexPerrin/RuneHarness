"""Custom ids on a server merge (docs/ARCHITECTURE.md "Custom ids"): our side of a clash gets a free id from upstream's own
fix_gameval_conflicts.py. A permanent varp is never moved: saves key it by number."""
import importlib.util
import os
import subprocess
import tempfile
import tomllib
from pathlib import Path

LIMIT = 65534   # the client reads 65535 as none
SCRIPT = "tools/scripts/fix_gameval_conflicts.py"
MANIFEST = ".data/gamevals-binary/max-ids.toml"


def upstream_tool(root: str):
    spec = importlib.util.spec_from_file_location("fix_gameval_conflicts", os.path.join(root, SCRIPT))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    m.MAX_ID = LIMIT
    return m


def names_at(repo_path: str, ref: str, tool) -> set:
    """(table, name) of every id authored at a ref: each place the tool reads, exported and read by the tool itself."""
    with tempfile.TemporaryDirectory() as d:
        files = subprocess.run(["git", "-C", repo_path, "ls-tree", "-r", "-z", "--name-only", ref, "content", "api", ".data/gamevals"], capture_output=True, text=True, check=True).stdout
        files = [f for f in files.split("\0") if f.endswith(("/gamevals.toml", ".rscm"))]
        if files:
            tar = subprocess.run(["git", "-C", repo_path, "archive", ref, *files], capture_output=True, check=True).stdout
            subprocess.run(["tar", "-x", "-C", d], input=tar, check=True)
        return set(tool.collect_entries(Path(d)))


def permanent_varps(root: str) -> set:
    names = set()
    r = subprocess.run(["git", "-C", root, "grep", "-l", "-F", "[[varp]]", "--", "*.toml"], capture_output=True, text=True)
    for f in r.stdout.splitlines():
        for v in tomllib.load(open(os.path.join(root, f), "rb")).get("varp", []):
            if v.get("scope") == "Perm" and str(v.get("id", "")).startswith("varp."):
                names.add(v["id"].removeprefix("varp."))
    return names


def losers(entries: dict, value, upstream: set, live: set) -> list:
    """The names that must move: past the limit, or sharing an id with a name that has the better claim to it: upstream's,
    then live's, then the first by name."""
    claims, out = {}, []
    rank = lambda k: (0 if k in upstream else 1 if k in live else 2, k)
    for k in sorted(entries, key=rank):
        v = value(entries[k])
        if v == -1:
            continue
        if v > LIMIT or (k[0], v) in claims:
            if k not in upstream:
                out.append(k)
        else:
            claims[(k[0], v)] = k
    return out


def renumber(repo, w: str, live: str, Refused, CouldNotRun) -> dict:
    """Rewrite the clashing ids of the merged worktree; returns {(table, name): (old, new)}."""
    root, tool = Path(w), upstream_tool(w)
    entries = tool.collect_entries(root)
    move = losers(entries, tool.preferred_value, names_at(repo.path, repo.base, tool), names_at(repo.path, live, tool))
    if not move:
        return {}
    if stuck := {n for t, n in move if t == "varp"} & permanent_varps(w):
        raise Refused([("ids/permanent-varp", f"varp.{n} clashes and saves key it by number -> move it by hand with its saved values") for n in sorted(stuck)])
    if not (root / MANIFEST).is_file():
        raise CouldNotRun(f"{MANIFEST} is missing in {w}: :or-cache:freshCache writes it")
    old = {k: tool.preferred_value(entries[k]) for k in move}
    tool.apply_plan(root, entries, {k: (old[k], -1, "clash") for k in move}, write=True)
    cleared = tool.collect_entries(root)
    plan = {k: p for k, p in tool.plan_reassignments(cleared, tool.load_max_ids(root)).items() if k in old}
    tool.apply_plan(root, cleared, plan, write=True)
    return {k: (old[k], plan[k][1]) for k in move}
