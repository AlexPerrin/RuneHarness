#!/usr/bin/env python3
"""What outlived its owner goes (docs/ARCHITECTURE.md "Stack"): `hd --follow` runs this every minute.

  stack/sweep.py   one line for each thing removed
Builds whose process is gone; test servers, their clients and databases, and mobiles whose process or run is gone; lookups whose session
is gone; the scratch folders of runs that ended; the images of trees nothing names. A deployed server is never one. When the machine stalls for memory with no build to end, the newest test server goes.
"""
import contextlib
import glob
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "harness")]
import desktop  # noqa: E402
import facts  # noqa: E402
import mobile  # noqa: E402
import room  # noqa: E402
import server  # noqa: E402
import store  # noqa: E402


def orphan(name: str, owner: str, runs: list) -> str:
    """Why nothing uses this server any more, '' while something may. owner: "<pid> <start tick>", '' for one a person
    started. runs: every run recorded; a server a run started is named after its change (harness/hook.py)."""
    if not owner:
        return ""
    pid, start = map(int, owner.split())
    if store.pid_start(pid) != start:
        return "its process is gone"
    its = [r for r in runs if (r["session_pid"], r["session_start"]) == (pid, start) and (name == r["change"] or name.startswith(r["change"] + "-"))]
    return "its run has ended" if its and all(r["ended_at"] for r in its) else ""


def remove(name: str) -> None:
    """Not `down`: that waits for the server to save, and this one's database goes with it."""
    desktop.stop(name)
    d = os.path.join(server.STATE, name)
    for m in os.listdir(d) if os.path.isdir(d) else ():
        if m.split("-")[0] == "mobile":
            mobile.stop(name, who=m[7:])
    server.sh("docker", "rm", "-f", server.container(name), check=False)
    server.sh("docker", "volume", "rm", "-f", server.container(name), check=False)


def phones(runs: list) -> dict:
    """{(server, who): why} of the mobiles nothing uses any more: one left up would hold every other start off for good."""
    out = {}
    for f in glob.glob(f"{server.STATE}/*/mobile*/owner"):
        name, m = f.split("/")[-3:-1]
        with contextlib.suppress(FileNotFoundError), open(f) as owner:   # stopped meanwhile
            if why := orphan(m[7:] or name, owner.read(), runs) or ("" if mobile.alive(os.path.dirname(f)) else "its launcher is gone"):
                out[name, m[7:]] = why
    return out


def named(runs: list) -> set:
    """The trees whose images something may still ask for: a container's, running or not; live's; the last one checked of each
    change that is open or has a live run, a library's being the server's that was built with it. A process that uses one holds it (room.hold)."""
    cfg = facts.config()
    servers = [r for r in cfg.repos.values() if r.server and not r.locked_in]
    out = {x for row in server.sh("docker", "ps", "-a", "--format", '{{.Image}}|{{.Label "hd.tree"}}').splitlines() for x in (row.split("|")[0].split(":")[-1], row.split("|")[1])}
    out |= {facts.git(r.path, "rev-parse", "--verify", f"{r.live_ref}^{{tree}}") for r in servers}
    last = {}
    with open(os.path.join(store.STATE, "steps.jsonl")) as f:   # not there: nothing says what was checked, and nothing goes
        for s in map(json.loads, f):
            if s["repo"] in {r.key for r in servers}:
                last[s["name"]] = s["tree"]
    alive = {r["change"] for r in runs}
    for c in facts.changes(cfg).values():
        if c.slug in alive or not (c.closed or facts.landing(cfg, c)):
            out |= {last.get(f"check-{c.slug}"), last.get("check-" + f"{c.repo.key}-{c.slug}"[:80])}   # land.py's names of its worktrees
    return out


def unnamed(runs: list) -> dict:
    """{tree: its images} of the trees nothing names. The images are listed first: one made after that is not looked at."""
    have = {}
    for x in server.sh("docker", "images", "--format", "{{.Repository}}:{{.Tag}}").splitlines():
        if m := re.fullmatch(r"(?:server|osrs-mcp):([0-9a-f]{40})", x):
            have.setdefault(m[1], []).append(x)
    names = named(runs) if have else set()
    return {tree: tags for tree, tags in have.items() if tree not in names}


def images(runs: list) -> int:
    """How many went. Never forced: docker itself keeps one a container made meanwhile uses."""
    n = 0
    for tree, tags in unnamed(runs).items():
        with room.unheld(tree) as free:
            for tag in tags if free else ():
                n += bool(server.sh("docker", "rmi", tag, check=False))
    return n


def scratch() -> list:
    """The scratch folders that went, their run having ended. Listed before the runs are read: a run is recorded before its folder is made."""
    top = os.path.join(store.STATE, "scratch")
    there = os.listdir(top) if os.path.isdir(top) else []
    live = {os.path.basename(store.scratch(r)) for r in store.live_runs(store.connect())}
    gone = [x for x in there if x not in live]
    for x in gone:
        shutil.rmtree(os.path.join(top, x), ignore_errors=True)
    return gone


def main() -> int:
    for x in scratch():
        print(f"swept    scratch of {x}: its run has ended")
    for unit in room.sweep():
        print(f"swept    {unit}: its process is gone")
    rows = server.sh("docker", "ps", "-a", "--filter", "label=hd.stack", "--format", '{{.Label "hd.stack"}}|{{.Label "hd.commit"}}|{{.Label "hd.owner"}}')   # newest first
    tests = [(name, owner) for name, commit, owner in (x.split("|") for x in rows.splitlines()) if not commit]
    runs = store.connect().execute("SELECT * FROM run").fetchall()
    gone = {name: why for name, owner in tests if (why := orphan(name, owner, runs))}
    if not gone and tests and not room.scopes() and room.stalled():
        gone = {tests[0][0]: "the machine stalled for memory"}
    for name, why in gone.items():
        remove(name)
        print(f"swept    server-of-{name}: {why}")
    for (name, who), why in phones(runs).items():
        mobile.stop(name, who=who)
        print(f"swept    the mobile of {name}{who and ' as ' + who}: {why}")
    for row in server.sh("docker", "ps", "-a", "--filter", "label=osrs-mcp.client", "--format", '{{.Names}} {{.Label "osrs-mcp.client"}}').splitlines():
        name, pid = row.split()
        if not store.pid_start(int(pid)):
            server.sh("docker", "rm", "-f", name, check=False)
            print(f"swept    {name}: its session is gone")
    if n := images(store.live_runs(store.connect())):
        print(f"swept    {n} images of trees nothing names")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (server.Failed, facts.GitError, OSError) as e:
        print(e)
        sys.exit(75)
