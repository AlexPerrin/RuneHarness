#!/usr/bin/env python3
"""What outlived its owner goes (docs/ARCHITECTURE.md "Stack"): store.sweep starts this when a run or a process that owns something ends.

  stack/sweep.py                 one line for each thing removed, and for each dev's worktree kept for its work
  stack/sweep.py <pid> <start>   the same once that process has ended; nothing when another waits for it already
  stack/sweep.py stalled         the same, the machine being stalled for memory
Builds whose process is gone; test servers, their clients and databases, and mobiles and desktops whose process or run is gone; lookups whose session
is gone; the scratch folders of runs that ended; the images and clientscripts of trees nothing names; what earlier versions of the harness left in Docker; the worktrees and branches of landed and closed changes,
a dev's with work no remote has being named and kept. A deployed server is never one. When the machine stalls for memory with no build to end, the newest test server goes.
"""
import contextlib
import fcntl
import glob
import json
import os
import re
import select
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "harness")]
import desktop  # noqa: E402
import facts  # noqa: E402
import land  # noqa: E402
import mobile  # noqa: E402
import room  # noqa: E402
import server  # noqa: E402
import store  # noqa: E402

# What earlier versions of the harness made in Docker, by the names they gave. Docker holds other projects' things too, so nothing else is looked at.
LEFT = {
    "container": re.compile("boot-[0-9a-f]{40}.*"),
    "image": re.compile("(or|osrs-openrune):.+|osrs-rsps-test:241"),
    "volume": re.compile("gradle(-[1-5]|-integration|-hunter-feat-pr|-server-token-auth|-server-cache-clientscript-name-hash|(-filestore){1,2}-cs2-group-name-hash)?"
                         "|or-cache-store(-[0-9a-f]{12})?|or-dl|openrune-dl-cache"
                         # anonymous ones, read: each is empty, or a database server's with no database in it
                         "|(1e9bcb7cc699|2bd797e94b80|2f87047227f0|3b9a80232d9d|40b8c08dd711|63da7d1b958a|3920a4bbc433|5674b435d535|a0fb4a66364c|c0a44b79b417|c2a5d0d274ce"
                         "|c30603b232af|e49b160463c0|fdb3ac164970)[0-9a-f]{52}"),
}
OURS = re.compile(r"/app/server/bin/app|-jar server\.jar|/app/osrs-mcp-")   # what an image of a server or of its lookups starts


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


def servers() -> list:
    """(name, the commit of a deployed one or '') of each server's container, running or not, the newest first."""
    rows = server.sh("docker", "ps", "-a", "--filter", "label=hd.stack", "--format", '{{.Label "hd.stack"}}|{{.Label "hd.commit"}}')
    return [tuple(x.split("|")) for x in rows.splitlines()]


def desktops(runs: list) -> dict:
    """{N: (server, why)} of the desktops nothing uses any more, whatever became of their servers. One started for a script goes with it, too. One for which no process is
    recorded goes once no server has its server's name; what a deploy replaces keeps that name in its label."""
    there = {name for name, _ in servers()}
    return {n: (name, why) for n, name, who, owner, script in desktop.every()
            if (why := orphan(who or name, owner, runs) or orphan("", script, []) or ("" if owner or name in there else "its server is gone"))}


def named(runs: list) -> set:
    """The trees whose images and clientscripts something may still ask for: a container's, running or not; live's; the last one checked of each
    change that is open or has a live run; a kept revision's (server.REVISION); a library's being the server's that was built with it. A process that uses one holds it (room.hold)."""
    cfg = facts.config()
    servers = [r for r in cfg.repos.values() if r.server and not r.locked_in]
    out = {x for row in server.sh("docker", "ps", "-a", "--format", '{{.Image}}|{{.Label "hd.tree"}}').splitlines() for x in (row.split("|")[0].split(":")[-1], row.split("|")[1])}
    out |= {facts.git(r.path, "rev-parse", "--verify", f"{r.live_ref}^{{tree}}") for r in servers}
    out |= {facts.git(r.path, "rev-parse", f"{at}^{{tree}}") for r in servers for _, _, at in facts.refs(r, server.REVISION)}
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
    """{tree: its images} of the trees nothing names, one with clientscripts alone too. Both are listed first: what is made after that is not looked at."""
    kept = server.scripts("")
    have = {x: [] for x in (os.listdir(kept) if os.path.isdir(kept) else ()) if re.fullmatch("[0-9a-f]{40}", x)}   # the rest are links of deployed servers
    for x in server.sh("docker", "images", "--format", "{{.Repository}}:{{.Tag}}").splitlines():
        if m := re.fullmatch(r"(?:server|osrs-mcp):([0-9a-f]{40})", x):
            have.setdefault(m[1], []).append(x)
    names = named(runs) if have else set()
    return {tree: tags for tree, tags in have.items() if tree not in names}


def images(runs: list) -> int:
    """How many images went; the clientscripts of their trees go too. Never forced: docker itself keeps one a container made meanwhile uses."""
    n = 0
    for tree, tags in unnamed(runs).items():
        with room.unheld(tree) as free:
            for tag in tags if free else ():
                n += bool(server.sh("docker", "rmi", tag, check=False))
            if free and os.path.isdir(server.scripts(tree)):   # gone in one step: a sweep killed here leaves no tree half its scripts
                gone = server.scripts("gone")
                shutil.rmtree(gone, ignore_errors=True)
                os.rename(server.scripts(tree), gone)
                shutil.rmtree(gone)
    return n


def leftovers() -> list:
    """What went of LEFT, and the images of ours that have no name. Never forced: docker keeps what a container has. It would take
    one of an image's two names though, so a name a container was made by is passed over here."""
    def rows(*a) -> list:
        return server.sh("docker", *a).splitlines()
    out = [f"container {x}: an earlier version's" for x in rows("ps", "-a", "--filter", "status=exited", "--format", "{{.Names}}")
           if LEFT["container"].fullmatch(x) and server.sh("docker", "rm", "-v", x, check=False)]
    has = set(rows("ps", "-a", "--format", "{{.Image}}"))
    out += [f"image {x}: an earlier version's" for x in rows("images", "--format", "{{.Repository}}:{{.Tag}}")
            if LEFT["image"].fullmatch(x) and not x.endswith(":<none>") and x not in has and server.sh("docker", "rmi", x, check=False)]
    out += [f"image {x[7:19]}: it has no name" for x in rows("images", "-q", "--no-trunc", "--filter", "dangling=true")
            if OURS.search(server.sh("docker", "inspect", "-f", "{{json .Config.Entrypoint}}", x, check=False)) and server.sh("docker", "rmi", x, check=False)]
    return out + [f"volume {x}: an earlier version's" for x in rows("volume", "ls", "-q", "--filter", "dangling=true")
                  if LEFT["volume"].fullmatch(x) and server.sh("docker", "volume", "rm", x, check=False)]


def work(w: str) -> str:
    """What a worktree holds that no remote has, '' for nothing. What git ignores is a build's, but for evidence and worktrees made inside."""
    lines = [x.split(None, 1) for x in facts.git(w, "status", "--porcelain", "--ignored").splitlines()]
    changed = [path for how, path in lines if how != "!!" or path.startswith(("evidence/", ".worktrees/"))]
    return f"uncommitted: {changed[0]}" + (f" and {len(changed) - 1} more" if changed[1:] else "") if changed else unpushed(w, "HEAD")


def unpushed(path: str, at: str) -> str:
    new = facts.git(path, "rev-list", "--abbrev-commit", at, "--not", "--remotes", "--tags").split()
    return f"unpushed: {new[0]}" + (f" and {len(new) - 1} more" if new[1:] else "") if new else ""


def worktrees(runs: list) -> list:
    """A line for each worktree and branch of a landed, released or closed change with no live run: gone, or why it stays. land.py's say what
    they are made of and hold no work (land.drop); a dev's is <slug>, and git itself refuses to remove one that changed meanwhile.
    Any other is a person's."""
    cfg, out, alive = facts.config(), [], {r["change"] for r in runs}
    every = facts.changes(cfg)
    known = {*every, *facts.packages(cfg, every)}   # a package is gone with its last open member
    done = {s: c for s, c in every.items() if s not in alive and (c.closed or facts.landing(cfg, c) or facts.released(c))}

    def over(what: str) -> bool:
        key, _, at = what.partition(":")
        return (key in done or key not in known) if not at else key in cfg.repos and facts.is_ancestor(cfg.repos[key], at, facts.live_commit(cfg.repos[key]))
    for repo in (r for r in cfg.repos.values() if r.drives):
        its = [c for c in done.values() if c.repo == repo]
        devs = {os.path.join(repo.path, ".worktrees", c.slug) for c in its}
        for entry in facts.git(repo.path, "worktree", "list", "--porcelain").split("\n\n"):
            w, made_of = entry.split("\n")[0].removeprefix("worktree "), re.search(rf"(?m)^locked {land.MADE_OF}(.*)$", entry)
            if not (all(map(over, made_of[1].split())) if made_of else w in devs and os.path.isdir(w)):
                continue
            with room.unheld(w) as free:
                try:
                    if free and not made_of and (why := work(w)):
                        out.append(f"kept     {w}: {why}")
                    elif free:
                        land.drop(repo, w) if made_of else facts.git(repo.path, "worktree", "remove", w)
                        out.append(f"swept    {w}: " + ("all it was made of" if made_of else "its change") + " is landed or closed")
                except (facts.GitError, OSError) as e:
                    out.append(f"kept     {w}: {e}")
        for line in facts.git(repo.path, "for-each-ref", "--format=%(refname) %(objectname)", land.EDITS).splitlines():
            ref, at = line.split()
            if ref.removeprefix(land.EDITS) in done or facts.is_ancestor(repo, f"{at}^^2", repo.live_ref):
                facts.git(repo.path, "update-ref", "-d", ref, at)   # what a dev committed on a merge that is live, or never will be
        used = set(re.findall(r"(?m)^branch refs/heads/(.*)$", facts.git(repo.path, "worktree", "list", "--porcelain")))
        for c in its:
            if c.branch in used or (c.feature and not c.closed) or not (at := facts.tip(c)) or unpushed(repo.path, at):
                continue   # a feature's package is made from its members' branches
            facts.git(repo.path, "update-ref", "-d", f"refs/heads/{c.branch}", at)   # refused when it moved
            out.append(f"swept    branch {c.branch} of {repo.key}, at {at[:9]}: its change is landed or closed")
    return out


def scratch() -> list:
    """The scratch folders that went, their run having ended. Listed before the runs are read: a run is recorded before its folder is made."""
    top = os.path.join(store.STATE, "scratch")
    there = os.listdir(top) if os.path.isdir(top) else []
    live = {os.path.basename(store.scratch(r)) for r in store.live_runs(store.connect())}
    gone = [x for x in there if x not in live]
    for x in gone:
        shutil.rmtree(os.path.join(top, x), ignore_errors=True)
    return gone


def ended(pid: int, start: int, lock) -> bool:
    """Waits for that process to end. False: another sweep waits for it already. A lock on the pid's byte says so."""
    try:
        fd = os.pidfd_open(pid)
    except ProcessLookupError:
        return True
    if store.pid_start(pid) != start:
        return True
    try:
        fcntl.lockf(lock, fcntl.LOCK_EX | fcntl.LOCK_NB, 1, pid)
    except OSError:
        return False
    select.select([fd], [], [])
    return True


def recorded() -> list:
    return store.connect().execute("SELECT * FROM run").fetchall()


def main(stalled: bool = False) -> int:
    for x in scratch():
        print(f"swept    scratch of {x}: its run has ended")
    for unit in room.sweep():
        print(f"swept    {unit}: its process is gone")
    tests = [name for name, commit in servers() if not commit]
    gone = 0
    for name in tests:
        with room.unheld(server.container(name)) as free:   # one that is held is being made, or played on by what made it: its end is looked at
            if free and (why := orphan(name, server.labels(name).get("hd.owner", ""), recorded())):   # as it is now: its name may be a new one's
                remove(name)
                gone += 1
                print(f"swept    server-of-{name}: {why}")
    if stalled and not gone and tests and not room.scopes():
        remove(tests[0])
        print(f"swept    server-of-{tests[0]}: the machine stalled for memory")
    for name, who in phones(recorded()):
        with room.unheld(mobile.directory(name, who)) as free:
            if free and (why := phones(recorded()).get((name, who))):
                mobile.stop(name, who=who)
                print(f"swept    the mobile of {name}{who and ' as ' + who}: {why}")
    for n, (name, _) in desktops(recorded()).items():
        with room.unheld(server.container(name)) as free:
            if free and (now := desktops(recorded()).get(n)) and now[0] == name:   # as it is now: its number may be a new one's
                desktop.remove(n, f"{desktop.DESK}/run/{n}")
                print(f"swept    desktop {n} of {name}: {now[1]}")
    for row in server.sh("docker", "ps", "-a", "--filter", "label=osrs-mcp.client", "--format", '{{.Names}} {{.Label "osrs-mcp.client"}}').splitlines():
        name, pid = row.split()
        if not store.pid_start(int(pid)):
            server.sh("docker", "rm", "-f", name, check=False)
            print(f"swept    {name}: its session is gone")
    if n := images(store.live_runs(store.connect())):
        print(f"swept    {n} images of trees nothing names")
    for x in leftovers():
        print(f"swept    {x}")
    for line in worktrees(store.live_runs(store.connect())):
        print(line)
    return 0


if __name__ == "__main__":
    os.makedirs(store.STATE, exist_ok=True)
    with open(os.path.join(store.STATE, "sweep.lock"), "a") as waits:
        if sys.argv[1:2] not in ([], ["stalled"]):
            if ended(int(sys.argv[1]), int(sys.argv[2]), waits):
                os.execv(sys.executable, [sys.executable, os.path.abspath(__file__)])   # as the harness is by now
            sys.exit(0)
    one = open(os.path.join(store.STATE, "sweep.lock"), "a")
    fcntl.flock(one, fcntl.LOCK_EX)   # one at a time, and each looks after what called for it
    try:
        sys.exit(main(sys.argv[1:] == ["stalled"]))
    except (server.Failed, facts.GitError, OSError) as e:
        print(e)
        sys.exit(75)
