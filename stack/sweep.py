#!/usr/bin/env python3
"""What outlived its owner goes (docs/ARCHITECTURE.md "Stack"): `hd --follow` runs this every minute.

  stack/sweep.py   one line for each thing removed
Builds whose process is gone; test servers, their clients and databases, whose process or run is gone; lookups whose session
is gone. A deployed server is never one. When the machine stalls for memory with no build to end, the newest test server goes.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "harness")]
import desktop  # noqa: E402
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


def main() -> int:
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
    for row in server.sh("docker", "ps", "-a", "--filter", "label=osrs-mcp.client", "--format", '{{.Names}} {{.Label "osrs-mcp.client"}}').splitlines():
        name, pid = row.split()
        if not store.pid_start(int(pid)):
            server.sh("docker", "rm", "-f", name, check=False)
            print(f"swept    {name}: its session is gone")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except server.Failed as e:
        print(e)
        sys.exit(75)
