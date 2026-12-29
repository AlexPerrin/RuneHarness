#!/usr/bin/env python3
"""Replay changes' scenarios on the merged tree (docs/ARCHITECTURE.md "Stack"): its server, the clients the scenarios
name, each at an account's first login when a change starts (`again` of stack/desktop.py and stack/mobile.py), so none reads what
another left; those of a criterion with `quests: assume-completed` after the rest, on a second server, of that quest mode; then, for one that
reads the loot tracker's scripts, whether each was sent after the inventory of its tick; then, for a scenario whose unit has official recordings, what our server sent, act by act, beside what they show (stack/ab.py); then
nothing left but the tree's image, on which `stack/server.py up` plays it by hand. Run by land.py in the merged worktree, which ./check has built.

  stack/replay.py <change>...
What a change passes is kept as soon as it is known, by the tree and its scenarios (land.py's HD_PASSED; by hand nothing is), and a later replay does not play it.
The changes that fail are played once more, they alone; what then passes is unsteady, and not kept. The first pass's FAIL lines are said, and kept
in state/stack/<worktree>.failed until its next replay, as each change ends. A premise (HD_PREMISE) stops at its first refused scenario
and plays nothing again.
exit 0 all passed · 1 FAIL lines, twice · 75 no server, no client, or unsteady
"""
import contextlib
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
import upstream  # noqa: E402
from upstream import MODES  # noqa: E402

START = {"desktop": ("desktop.py",), "admin": ("desktop.py", "admin"), "mobile": ("mobile.py",), "mobile_admin": ("mobile.py", "admin")}   # hd.yaml `clients`: what starts each
PHONE = [c for c in START if START[c][0] == "mobile.py"]   # one emulator, its app signed in anew as each: a server has one mobile, and the machine memory for no second


def plays_on(change, quests="") -> set:
    """The clients a change's scenarios name; quests: those of that quest mode alone."""
    return {c for x in change.criteria if x.get("steps") and quests in ("", x.get("quests", MODES[0])) for c in x.get("on", ["desktop"])}


def tracked(change, quests: str) -> bool:
    """A scenario of it on a desktop reads the loot tracker's scripts, whose order its recording shows."""
    return any("loot" in upstream.shown([x]) for x in change.criteria if x.get("steps") and x.get("quests", MODES[0]) == quests)


def parts(on: set) -> list:
    """The clients of a change in the runs that play it: one run, or one for each player its one phone is."""
    phone = [c for c in PHONE if c in on]
    return [on - set(phone[1:]), *({c} for c in phone[1:])]


def clients(name: str, on: set, up: dict) -> dict:
    """What tells verify.py each client's port or serial and its account, all at once: one that is up (its answer of before) is at a first login again, another starts."""
    def words(c):
        was = next((json.loads(up[k]) for x in (PHONE if c in PHONE else [c]) if (k := f"HD_{x.upper()}") in up), {})
        return ["again", name, *([was["port"]] if "port" in was else [])] if was else ["start", name]
    runs = {c: subprocess.Popen([sys.executable, os.path.join(HERE, START[c][0]), *words(c), *START[c][1:]], stdout=subprocess.PIPE, text=True) for c in sorted(on)}
    said = {c: p.communicate()[0] for c, p in runs.items()}
    if bad := [c for c, p in runs.items() if p.returncode]:
        raise server.Failed(said[bad[0]].strip())
    named = {c: re.search(r"\b(port|serial) (\S+) account (\S+)", said[c]).groups() for c in on}
    return {f"HD_{c.upper()}": json.dumps({by: which, "account": account}) for c, (by, which, account) in named.items()}


def fails(said: str) -> list:
    return [x for x in said.splitlines() if x.startswith("FAIL ")]


def main(slugs: list) -> int:
    checkout = os.getcwd()
    name, changes = os.path.basename(checkout), facts.changes(facts.config())
    folder, passed = os.environ.get("HD_RECORDINGS", ""), os.environ.get("HD_PASSED", "")
    files = {s: f"{passed}{s}{facts.scenarios([x for x in changes[s].criteria if x.get('steps')])}" for s in slugs if passed}   # as they are now: one edited while this plays is another
    if before := [s for s in slugs if s in files and os.path.exists(files[s])]:
        print(f"passed on this tree before, not played: {' '.join(before)}", flush=True)
        slugs = [s for s in slugs if s not in before]
    on = sorted({c for s in slugs for c in plays_on(changes[s])})
    failed = os.path.join(server.STATE, f"{name}.failed")   # beside the server's folder, which the next server clears

    def tell(lines: str) -> None:
        """What the first pass refuses, before anything else is played: a replay stopped later leaves it. No line starts with FAIL, which land.py reads as the change's."""
        if told := "".join(f"first pass: {x}\n" for x in fails(lines)):
            with open(failed, "a") as f:
                f.write(told)
            print(told, end="", flush=True)

    def keep(s: str) -> None:
        if s in files:
            os.makedirs(os.path.dirname(files[s]), exist_ok=True)
            open(files[s], "w").close()

    def played(slugs: list, tell=lambda lines: None, keep=lambda s: None) -> tuple:
        """(exit, what each change said): their scenarios on a server and clients of their own, each change on clients at a first login; those of the
        other quest mode after, on a server of that mode. A change is kept once all of it passed."""
        code, said, left = 0, dict.fromkeys(slugs, ""), [(s, q) for q in MODES for s in slugs if plays_on(changes[s], q)]

        def over(s: str, quests: str) -> None:
            left.remove((s, quests))
            if s not in {x for x, _ in left} and not fails(said[s]):
                keep(s)
        for quests in dict.fromkeys(q for _, q in left):
            code = serve([s for s, q in left if q == quests], quests, said, tell, over) or code
            if code not in (0, 1):
                break
        return code, said

    def serve(slugs: list, quests: str, said: dict, tell, over) -> int:
        """One server's plays. Those on the phone first, one after another, then it is gone: another run may wait for it."""
        code, up, logins = 0, {}, {}
        try:
            server.up(name, tree, quests, owner=os.getpid())
            plays = [(s, part) for s in slugs for part in parts(plays_on(changes[s], quests))]
            on_phone = [p for p in plays if p[1] & set(PHONE)]
            looted = {s for s in slugs if tracked(changes[s], quests)}
            compared = {s for s in slugs if folder and quests == MODES[0] and any(x.get("recorded") for x in changes[s].criteria)}
            left = [s for s, _ in plays]
            for n, (s, on) in enumerate(on_phone + [p for p in plays if p not in on_phone], 1):
                before = desktop.recordings(name) if s in looted else set()
                up |= clients(name, on, up)   # started when a change first needs it, as in that change's own check
                one = subprocess.run([sys.executable, os.path.join(HERE, "verify.py"), s], env={**os.environ, **up, "HD_ON": " ".join(on), "HD_QUESTS": quests}, stdout=subprocess.PIPE, text=True)
                if s in looted:   # the logins it was played in
                    logins.setdefault(s, set()).update(desktop.recordings(name) - before)
                said[s] += one.stdout
                tell(one.stdout)
                code = one.returncode or code
                if one.returncode == 1 and not fails(one.stdout):   # it ended on an error of its own: nothing was played
                    raise server.Failed(f"verify.py could not play {s}")
                if one.returncode not in (0, 1):   # what tells why goes with the clients, below
                    said[s] += f"kept: {desktop.unanswered(name, one.stdout)}\n"
                    break
                left.remove(s)
                if s not in {*left, *compared, *looted}:
                    over(s, quests)
                if n == len(on_phone):
                    mobile.stop(name)
            if code in (0, 1):   # what passed is compared whatever another change failed
                read = [s for s in slugs if s in compared | looted]
                passed = [s for s in read if not fails(said[s])]
                texts, bad = desktop.transcripts(name, *[v["port"] for v in map(json.loads, up.values()) if "port" in v]) if passed else ({}, {})
                for s, line in [*beside([s for s in passed if s in compared], list(texts.values()), bad), *ordered([s for s in passed if s in looted], logins, texts, bad)]:
                    said[s] += line
                    tell(line)
                    code = 1 if fails(line) else code
                for s in read:
                    over(s, quests)
            return code
        except server.Failed:   # a client that could not sign in says only that: the server's log, gone with it, has the reason
            with open(os.path.join(server.STATE, name, "failed-server.log"), "w") as f:
                f.write(server.logs(name))
            raise
        finally:
            desktop.stop(name)
            mobile.stop(name)
            server.down(name)

    def ordered(slugs: list, logins: dict, texts: dict, bad: dict):
        """(change, line) for each change that reads the loot tracker's scripts: whether one was sent before the inventory of its tick."""
        for s in slugs:
            mine = sorted(logins[s])
            why = next(filter(None, [*(ab.early(texts[b]) for b in mine if b in texts), *(bad[b] for b in mine if b in bad)]), "")
            if not why and not any(b in texts for b in mine):
                why = "no login of a desktop was seen in its play"
            yield s, f"FAIL verify/loot-order@recording {s}: {why} -> the inventory first, then the loot tracker, as in every official recording\n" if why else f"ok {s} loot-order@recording\n"

    def beside(slugs: list, ours: list, bad: dict):
        """(change, line) for each recorded option, its scenarios having passed: what our server sent after each recorded option and the acts that follow it, against the official recordings."""
        recorded = {(s, x["id"], op): ids for s in slugs for x in changes[s].criteria for op, ids in x.get("recorded", {}).items()}
        compared = {}
        for (s, id, op), ids in recorded.items() if ours else ():
            if op not in compared:
                files = ab.recordings(folder, ids, op)
                compared[op] = *ab.compare(ours, (open(p, errors="replace").read() for p in files), op), ", ".join(os.path.basename(p)[:-4] for p in files)
            why, what, shown = compared[op]
            if why is None:
                yield s, f"ok {s} {id}@recording not compared: rsprox {shown} shows {what}\n"
            elif why:
                yield s, f"FAIL verify/{id}@recording {s}: after {op}, {'; '.join(why)} -> rsprox {shown}\n"
            else:
                yield s, f"ok {s} {id}@recording after {what}, as rsprox {shown}\n"
        for s in dict.fromkeys(s for s, _, _ in recorded) if not ours else ():
            yield s, f"FAIL verify/recording@recording {s}: {'; '.join(bad.values()) or 'RSProx wrote no recording of a desktop of the replay'} -> stack/desktop.py transcripts\n"

    try:
        if missing := [c for c in on if c not in START]:
            raise server.Failed(f"no bring-up for the client {', '.join(missing)}")
        tree = server.built(checkout, os.environ["HD_LIVE"])
        if not on:
            return 0
        with contextlib.suppress(FileNotFoundError):
            os.remove(failed)
        code, said = played(slugs, tell, keep)
        if code != 1 or os.environ.get("HD_PREMISE"):   # a premise's refusal starts a dev run, whose check plays it again
            print("".join(said.values()), end="")
            return code
        code, again = played([s for s in slugs if fails(said[s])])   # a refusal is one that repeats
        print("".join(again.values()), end="")
        if code:
            return code
        print(f"unsteady, neither passed nor refused: failed once, then passed on fresh accounts: {' '.join(again)}; the next replay of this tree plays them and nothing that passed; what failed: {failed}")
        return 75
    except server.Failed as e:
        print(e)
        return 75


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
