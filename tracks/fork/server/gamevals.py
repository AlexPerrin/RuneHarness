#!/usr/bin/env python3
"""Custom gameval ids, unique across everything that goes live together: upstream main, the permanent pins, staging and
every open dev head (a dev ref already merged into upstream main or staging is done: its ids are on that member).
  gamevals.py check [<ref>]      ids of <ref> (default $TCOMMIT) that another member, or <ref> itself, holds under another name; exit 1 if any.
                                 Upstream main never renumbers; between two of ours the earlier taker keeps the id.
  gamevals.py assign <worktree>  every `name = -1` in <worktree> gets the highest id free in every member, below 65535
                                 (the client reads an unsigned short -1 as 65535: no id).
Env: CLONE (the fork clone, remotes origin = upstream and fork), HD_ROOT (the harness: hd.yaml's `repos.fork.pins`), SLUG.
The pins are read from hd.yaml, so a hand-run assign and the gate's check see one member list.
The official ids are the cache's (.data/gamevals-binary/max-ids.toml); every id above a table's max is ours.
"""
import os, re, subprocess, sys
import yaml
from collections import defaultdict
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))   # this checkout: its state/ is the one its hd writes

SECTION = re.compile(r"^\s*\[gamevals\.([^.\]]+)\]\s*$")
KV = re.compile(r"^(\s*)([^=#\[]+?)(\s*=\s*)(-?\d+)(\s*)$")
TOP = {"area": 32766}  # the server keeps area ids in a short
SENTINEL = 65535  # an unsigned short -1: the client's "none"
CLONE = os.environ.get("CLONE") or os.path.expanduser("~/src/OpenRune-Server")


def git(*a):
    return subprocess.run(["git", "-C", CLONE, *a], capture_output=True, text=True).stdout


def files(ref):
    return [p for p in git("ls-tree", "-r", "--name-only", ref).split()
            if (p.endswith("/gamevals.toml") and p.startswith(("content/", "api/")) and not {"build", "out", "target"} & set(p.lower().split("/")))
            or (p.startswith(".data/gamevals/") and p.endswith(".rscm"))]


def entries(text, path):
    """(table, name, id) per gameval line; a .rscm file is one table named by the file."""
    table = os.path.basename(path)[:-5] if path.endswith(".rscm") else None
    for line in text.splitlines():
        if (s := SECTION.match(line)):
            table = None if s.group(1) == "dbcol" else s.group(1)
            continue
        if table and (m := KV.match(line.strip() if path.endswith(".rscm") else line)):
            yield table, m.group(2).strip(), int(m.group(4))


def parse_max(text):
    text = text.split("[max_ids]", 1)[-1]
    return {k.strip(): int(v) for k, v in (l.split("=", 1) for l in text.splitlines() if "=" in l and not l.strip().startswith("#"))}


def maxes(ref):
    mx = parse_max(git("show", f"{ref}:.data/gamevals-binary/max-ids.toml"))
    if not mx:
        sys.exit(f"max-ids.toml missing at {ref[:9]}")
    return mx


def ids(ref, mx):
    """{(table, id): names} of the ids at <ref> above the given maxes; a merged tree can hold one id under two names."""
    out = defaultdict(set)
    for p in files(ref):
        for t, n, i in entries(git("show", f"{ref}:{p}"), p):
            if i > mx.get(t, -1):
                out[t, i].add(n)
    return out


def members():
    own = f"dev/{os.environ.get('SLUG', '')}"
    cfg = os.path.join(os.environ.get("HD_ROOT") or ROOT, "hd.yaml")
    out = [("upstream main", "origin/main"), ("staging", "fork/staging")] + [(p, f"fork/{p}") for p in (next(iter(p)) if isinstance(p, dict) else p for p in yaml.safe_load(open(cfg))["repos"]["fork"].get("pins") or [])]
    for r in git("for-each-ref", "--format=%(refname:short)", "refs/remotes/fork/dev/").split():
        b = r[len("fork/"):]
        if b != own and all(subprocess.run(["git", "-C", CLONE, "merge-base", "--is-ancestor", r, m]).returncode for m in ("origin/main", "fork/staging")):
            out.append((b, r))
    return out


def first(ref, name, i):
    ts = git("log", "--format=%ct", "-G", rf"^\s*{re.escape(name)}\s*=\s*{i}\s*$", ref, "--").split()
    return int(ts[-1]) if ts else 0


def check(ref):
    mx = maxes(ref)
    mine = ids(ref, mx)
    bad = [f"area.{n} = {i} is past the server's area limit {TOP['area']}" for (t, i), ns in mine.items() if t == "area" and i > TOP["area"] for n in sorted(ns)]
    main = ids("origin/main", mx)
    ours = {k: left for k, ns in mine.items() if (left := ns - main.get(k, set()))}
    bad += [f"{t}.{n} = {i} is the unsigned short -1 the client reads as no id: renumber (name = -1, then gamevals.py assign)" for (t, i), ns in ours.items() if i >= SENTINEL for n in sorted(ns)]
    clashes = {}   # (table, id, our name, the other): the first member that holds the other; the head itself comes last
    for label, r in members() + [("this head", ref)]:
        theirs = mine if r == ref else ids(r, mx)
        for t, i in ours.keys() & theirs.keys():
            for n in ours[t, i]:
                for m in theirs[t, i] - {n}:
                    if (t, i, n, m) not in clashes and (label == "upstream main" or (first(r, m, i), m) < (first(ref, n, i), n)):
                        clashes[t, i, n, m] = label
    bad += [f"{t}.{n} = {i} is {t}.{m} on {label}, which had it first: renumber (name = -1, then gamevals.py assign)" for (t, i, n, m), label in sorted(clashes.items())]
    print("\n".join(bad) or f"gameval ids at {ref[:9]}: unique across upstream main, staging, the pins and the open dev heads")
    return 1 if bad else 0


def assign(tree):
    taken = defaultdict(set)
    mx = parse_max(open(os.path.join(tree, ".data/gamevals-binary/max-ids.toml")).read())
    for _, r in members():
        for t, i in ids(r, mx):
            taken[t].add(i)
    paths = [os.path.join(d, f) for base in ("content", "api") for d, _, fs in os.walk(os.path.join(tree, base))
             if not {"build", "out", "target"} & set(d.lower().split(os.sep)) for f in fs if f == "gamevals.toml"]
    gv = os.path.join(tree, ".data", "gamevals")
    paths += [os.path.join(gv, f) for f in sorted(os.listdir(gv)) if f.endswith(".rscm")] if os.path.isdir(gv) else []
    for p in paths:
        for t, _, i in entries(open(p).read(), p):
            taken[t].add(i)
    for p in paths:
        lines, table, changed = open(p).read().split("\n"), os.path.basename(p)[:-5] if p.endswith(".rscm") else None, False
        for k, line in enumerate(lines):
            if (s := SECTION.match(line)):
                table = None if s.group(1) == "dbcol" else s.group(1)
                continue
            if table and (m := KV.match(line.strip() if p.endswith(".rscm") else line)) and m.group(4) == "-1":
                new = next(i for i in range(TOP.get(table, SENTINEL - 1), mx.get(table, -1), -1) if i not in taken[table])
                taken[table].add(new)
                lines[k] = re.sub(r"-1(\s*)$", rf"{new}\1", line)
                changed = True
                print(f"{table}.{m.group(2).strip()} = {new}")
        if changed:
            open(p, "w").write("\n".join(lines))


if __name__ == "__main__":
    ref = sys.argv[2] if len(sys.argv) > 2 else os.environ.get("TCOMMIT")
    if len(sys.argv) < 2 or sys.argv[1] not in ("check", "assign") or not ref:
        sys.exit("usage: gamevals.py check [<ref>] | assign <worktree>   (check needs a ref or $TCOMMIT)")
    sys.exit(check(ref) if sys.argv[1] == "check" else assign(ref))
