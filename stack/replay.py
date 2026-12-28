#!/usr/bin/env python3
"""Replay changes' scenarios on the merged tree (docs/ARCHITECTURE.md "Stack"): its server, the clients the scenarios
name, each at an account's first login when a change starts (`again` of stack/desktop.py and stack/mobile.py), so none reads what
another left; then, for a scenario whose unit has official recordings, what our server sent beside what they show (stack/ab.py); then
nothing left but the tree's image, on which `stack/server.py up` plays it by hand. Run by land.py in the merged worktree, which ./check has built.

  stack/replay.py <change>...
A scenario that fails is played once more; one that then passes is unsteady. A premise (HD_PREMISE) stops at its first
refused scenario and plays nothing again.
exit 0 all passed · 1 FAIL lines, twice · 75 no server, no client, or unsteady
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "harness")]
import ab  # noqa: E402
import desktop  # noqa: E402
import facts  # noqa: E402
import mobile  # noqa: E402
import server  # noqa: E402

START = {"desktop": ("desktop.py", "port"), "admin": ("desktop.py", "port", "admin"), "mobile": ("mobile.py", "serial")}   # hd.yaml `clients`: what
# starts each, and what of its answer names it to its devtools


def plays_on(change) -> set:
    return {c for x in change.criteria if x.get("steps") for c in x.get("on", ["desktop"])}


def clients(name: str, on: set, up: dict) -> dict:
    """What tells verify.py each client's port, all at once: one that is up (its answer of before) is at a first login again, another starts."""
    def words(c):
        was = json.loads(up[f"HD_{c.upper()}"]) if f"HD_{c.upper()}" in up else {}
        return ["again", name, *([str(was["port"])] if "port" in was else [])] if was else ["start", name]
    runs = {c: subprocess.Popen([sys.executable, os.path.join(HERE, START[c][0]), *words(c), *START[c][2:]], stdout=subprocess.PIPE, text=True) for c in sorted(on)}
    said = {c: p.communicate()[0] for c, p in runs.items()}
    if bad := [c for c, p in runs.items() if p.returncode]:
        raise server.Failed(said[bad[0]].strip())
    named = {c: re.search(rf"\b{START[c][1]} (\S+)", said[c])[1] for c in on}
    return {f"HD_{c.upper()}": json.dumps({START[c][1]: int(v) if v.isdigit() else v}) for c, v in named.items()}


def main(slugs: list) -> int:
    checkout = os.getcwd()
    name, changes = os.path.basename(checkout), facts.changes(facts.config())
    on = sorted({c for s in slugs for c in plays_on(changes[s])})
    def played() -> subprocess.CompletedProcess:
        """The scenarios on a server and clients of their own, each change on clients at a first login."""
        r, up = subprocess.CompletedProcess([], 0, ""), {}
        try:
            server.up(name, tree, owner=os.getpid())
            for s in slugs:
                up |= clients(name, plays_on(changes[s]), up)   # started when a change first needs it, as in that change's own check
                one = subprocess.run([sys.executable, os.path.join(HERE, "verify.py"), s], env={**os.environ, **up}, stdout=subprocess.PIPE, text=True)
                r.stdout += one.stdout
                r.returncode = one.returncode or r.returncode
                if one.returncode == 1 and "FAIL " not in one.stdout:   # it ended on an error of its own: nothing was played
                    raise server.Failed(f"verify.py could not play {s}")
                if one.returncode not in (0, 1):
                    break
            return r if r.returncode else beside(r)
        except server.Failed:   # a client that could not sign in says only that: the server's log, gone with it, has the reason
            with open(os.path.join(server.STATE, name, "failed-server.log"), "w") as f:
                f.write(server.logs(name))
            raise
        finally:
            desktop.stop(name)
            mobile.stop(name)
            server.down(name)

    def beside(r: subprocess.CompletedProcess) -> subprocess.CompletedProcess:
        """The scenarios passed: what our server sent after each recorded option, against the official recordings of it."""
        recorded = {(s, x["id"], op): ids for s in slugs for x in changes[s].criteria for op, ids in x.get("recorded", {}).items()}
        folder = os.environ.get("HD_RECORDINGS", "")
        ours = desktop.transcripts(name) if recorded and folder else []
        for (s, id, op), ids in recorded.items() if ours else ():
            official = [open(p, errors="replace").read() for i in ids if os.path.exists(p := os.path.join(folder, i + ".txt"))]
            why = ab.compare(ours, official, op)
            if why is None:
                r.stdout += f"ok {s} {id}@recording not compared: rsprox {', '.join(ids)} shows {op} only walked away from\n"
            elif why:
                r.stdout += f"FAIL verify/{id}@recording {s}: after {op}, {'; '.join(why)} -> rsprox {', '.join(ids)}\n"
                r.returncode = 1
            else:
                r.stdout += f"ok {s} {id}@recording after {op}, as rsprox {', '.join(ids)}\n"
        if recorded and folder and not ours:
            r.stdout += "FAIL verify/recording@recording " + slugs[0] + ": no desktop of the replay left an RSProx recording that decodes -> stack/desktop.py transcripts\n"
            r.returncode = 1
        return r

    try:
        if missing := [c for c in on if c not in START]:
            raise server.Failed(f"no bring-up for the client {', '.join(missing)}")
        tree = server.built(checkout, os.environ["HD_LIVE"])
        if not on:
            return 0
        first = played()
        if first.returncode != 1 or os.environ.get("HD_PREMISE"):   # a premise's refusal starts a dev run, whose check plays it again
            print(first.stdout, end="")
            return first.returncode
        again = played()   # a refusal is one that repeats
        if again.returncode:
            print(again.stdout, end="")
            return again.returncode
        print("unsteady, neither passed nor refused: failed once, then passed on fresh accounts\n" + first.stdout.replace("FAIL ", "first: "), end="")
        return 75
    except server.Failed as e:
        print(e)
        return 75


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
