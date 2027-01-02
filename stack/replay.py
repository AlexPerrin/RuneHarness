#!/usr/bin/env python3
"""Replay changes' scenarios on the merged tree (docs/ARCHITECTURE.md "Stack"): its server, the clients the scenarios
name, one at a time (given up with the server between two scenarios to what waits for what they hold with fewer), each at an account's first login when a scenario starts (`again` of stack/desktop.py and stack/mobile.py), so none reads what
another left on its account; what one leaves in the world (a trap, an item on the ground) is there for the next, until the server goes; those of a criterion with `quests: assume-completed` after the rest, on a second server, of that quest mode; then, for one that
reads the loot tracker's scripts, whether each was sent after the inventory of its tick; then, for a scenario whose unit has official recordings, what our server sent, act by act, beside what they show (stack/ab.py); then
nothing left but the tree's image, on which `stack/server.py up` plays it by hand. Run by land.py in the merged worktree, which ./check has built.

  stack/replay.py <change>[/<scenario>]... [--propose <file>]   the last change's criteria as that file, hd ask's, corrects them: by hand
What the last replay of the same change refused is played first, then what has not passed on a tree of it, then what passed, the latest pass last (`turns`): each on a server of its own.
What a change passes is kept as soon as it is known, by the tree and its scenarios (land.py's HD_PASSED; by hand nothing is), and a later replay does not play it.
The changes that fail are played once more, they alone; what then passes is unsteady, and not kept. The first pass's FAIL lines are said, and kept
in state/stack/<worktree>.failed until its next replay, as each change ends. A premise (HD_PREMISE) stops at a change's first refused scenario
and plays nothing again.
exit 0 all passed · 1 FAIL lines, twice · 75 no server, no client, or unsteady
"""
import contextlib
import functools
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
import memory  # noqa: E402
import mobile  # noqa: E402
import server  # noqa: E402
import store  # noqa: E402
import upstream  # noqa: E402
import verify  # noqa: E402
from upstream import MODES  # noqa: E402

START = {"desktop": ("desktop.py",), "admin": ("desktop.py", "admin"), "mobile": ("mobile.py",), "mobile_admin": ("mobile.py", "admin")}   # hd.yaml `clients`: what starts each
PHONE = [c for c in START if START[c][0] == "mobile.py"]   # one emulator, its app signed in anew as each: a server has one mobile, and the machine memory for no second


def client(name: str, c: str, up: dict, promise: str, left: int) -> dict:
    """What tells verify.py that client's port or serial and its account: one that is up (its answer of before) is at a first login again, else it starts."""
    was = next((json.loads(up[k]) for x in (PHONE if c in PHONE else [c]) if (k := f"HD_{x.upper()}") in up), {})
    words = ["again", name, *([was["port"]] if "port" in was else [])] if was else ["start", name]
    p = subprocess.run([sys.executable, os.path.join(HERE, START[c][0]), *words, *START[c][1:]], env={**os.environ, "HD_PROMISE": promise, "HD_PLAYS": str(left)}, stdout=subprocess.PIPE, text=True)
    if p.returncode:
        raise server.Failed(p.stdout.strip())
    by, which, account = re.search(r"\b(port|serial) (\S+) account (\S+)", p.stdout).groups()
    return {f"HD_{c.upper()}": json.dumps({by: which, "account": account})}


def machine(c: str) -> str:
    """What that client plays on: one phone for all of its kind, or a desktop of its own."""
    return "phone" if c in PHONE else c


def kind(c: str) -> str:
    """What of memory.TAKES it is."""
    return "phone" if c in PHONE else "desktop"


def to_play(plays: list) -> int:
    """How many are left on the kind of client they play on next: on the phone, which goes after its last, or on desktops."""
    return sum(kind(c) == kind(plays[0][2]) for _, _, c in plays)


def clear(name: str) -> None:
    """Nothing is up under that name."""
    desktop.stop(name)
    mobile.stop(name)
    server.down(name)


def fails(said: str) -> list:
    return [x for x in said.splitlines() if x.startswith("FAIL ")]


def turns(name: str, passed: str, files: dict) -> dict:
    """{change: its turn}, of those in files, {change: the file of its pass on this tree}: 0 where the last replay of the same change, its check's or
    its landing's, refused it, 1 where no tree of it before this one has its pass, then by the last tree that has, the latest last. passed: HD_PASSED."""
    names, refused, trees = {name, *(f"{kind}-{name.partition('-')[2]}" for kind in ("check", "land"))}, set(), {}
    for x in names:
        with contextlib.suppress(FileNotFoundError), open(os.path.join(server.STATE, f"{x}.failed")) as f:
            refused |= set(re.findall(r"(?m)^first pass: FAIL \S+ ([^\s:]+):", f.read()))
    folder, this = os.path.split(passed)
    with contextlib.suppress(FileNotFoundError), open(os.path.join(store.STATE, "steps.jsonl")) as f:
        for x in map(json.loads, f):
            if x["name"] in names and x["repo"] == os.path.basename(folder) and f"{x['tree']}-" != this:
                trees.pop(x["tree"], None)   # the last time it was checked is what counts
                trees[x["tree"]] = None
    had = {s: [n for n, tree in enumerate(trees, 2) if os.path.exists(os.path.join(folder, f"{tree}-{file[len(passed):]}"))] for s, file in files.items()}
    return {s: 0 if s in refused else max(had[s], default=1) for s in files}


def main(asked: list) -> int:
    checkout, only = os.getcwd(), {}
    asked, file = (asked[:-2], asked[-1]) if asked[-2:-1] == ["--propose"] else (asked, "")
    for slug, id, _ in map(verify.asked, asked):
        only.setdefault(slug, []).append(id)
    slugs, only = list(only), {s: () if "" in ids else ids for s, ids in only.items()}
    name, cfg = os.path.basename(checkout), facts.config()
    changes = facts.changes(cfg)
    if file:
        facts.propose(changes[slugs[-1]], file)
    folder, passed = os.environ.get("HD_RECORDINGS", ""), os.environ.get("HD_PASSED", "")
    official = functools.cache(lambda: ab.official(folder))
    files = {s: f"{passed}{s}{facts.scenarios([x for x in changes[s].criteria if x.get('steps')])}" for s in slugs if passed and not only[s]}   # as they are now: one edited while this plays is another
    if before := [s for s in slugs if s in files and os.path.exists(files[s])]:
        print(f"passed on this tree before, not played: {' '.join(before)}", flush=True)
        slugs = [s for s in slugs if s not in before]
    if unknown := [f"{s}/{i}" for s in slugs for i in only[s] if i not in {x["id"] for x, _ in verify.plays(changes[s])}]:
        print(f"no such scenario: {', '.join(unknown)}")
        return 75
    plays_in = lambda s, quests: [(x, c) for x, c in verify.plays(changes[s]) if x.get("quests", MODES[0]) == quests and (not only[s] or x["id"] in only[s])]
    on = sorted({c for s in slugs for q in MODES for _, c in plays_in(s, q)})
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
        """(exit, what each change said): their scenarios on a server and clients of their own, each on a client at a first login; those of the
        other quest mode after, on a server of that mode. A change is kept once all of it passed."""
        code, said, left = 0, dict.fromkeys(slugs, ""), [(s, q) for q in MODES for s in slugs if plays_in(s, q)]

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
        """One server's plays, one client after another, as each scenario plays on one: those on the phone first, then it is gone, as another run may wait
        for it. The server is brought up once Windows has the memory of a client, which stays this replay's until the server goes: with its client,
        where another waits for what they hold with fewer scenarios, and what is left is played on another server once it is this one's turn again."""
        plays = sorted(((s, x["id"], c) for s in slugs for x, c in plays_in(s, quests)), key=lambda p: (machine(p[2]) != "phone", machine(p[2])))
        code, more, behind, seen = 0, 0, "", ({}, {}, {})
        while plays:
            first = kind(plays[0][2])
            with memory.promised(first, name, more=more, plays=to_play(plays), behind=behind) as promise:
                try:
                    had = memory.unpromised(promise)
                    server.up(name, tree, quests, owner=os.getpid())
                    has = memory.unpromised(promise)
                    took = min(max(had - has, 0), memory.SERVER)   # of Windows' memory. The rest is others'
                    if has >= memory.TAKES[first] + memory.SPARE:
                        now, behind = play(plays, slugs, quests, said, tell, over, promise, took, seen)
                        code = now or code
                        if code not in (0, 1):
                            break
                        continue
                    more = took   # the server goes, and this waits for that too
                    print(f"the server left Windows {has:.1f} GB, too little for the {first}: it goes until there is more", file=sys.stderr, flush=True)
                except server.Failed:   # a client that could not sign in says only that: the server's log, gone with it, has the reason
                    with open(os.path.join(server.STATE, name, "failed-server.log"), "w") as f:
                        f.write(server.logs(name))
                    raise
                finally:
                    clear(name)
        return code

    def play(plays: list, slugs: list, quests: str, said: dict, tell, over, promise: str, took: float, seen: tuple) -> tuple:
        """(exit, whom it gives way to or ''). Takes each play off the list as it is played: what is left there at the end was not. seen: the logins of each change,
        what RSProx recorded of them and why there is none, on every server these are played on."""
        code, up, now, (logins, texts, bad) = 0, {}, "", seen
        looted = {s for s in slugs if any("loot" in upstream.shown([x]) for x, _ in plays_in(s, quests))}   # one on a desktop reads the loot tracker's scripts, whose order its recording shows
        compared = {s for s in slugs if folder and quests == MODES[0] and any(x.get("recorded") for x, _ in plays_in(s, quests))}
        held = {s for s in slugs for _, c in plays_in(s, quests) if folder and c not in PHONE}   # what our server says on a desktop is held to what the official game is recorded saying
        new = {s for s in held if not facts.landing(cfg, changes[s])}   # and refused of these alone: no landing is the fix of what was live before it
        left = [s for s, *_ in plays]

        def record() -> None:
            """What RSProx recorded of the desktop that is up, in the logins of the changes that are compared and did not fail: no other is read."""
            if now != "phone" and (only := {b for s, its in logins.items() if not fails(said[s]) for b in its}):
                for known, new in zip((texts, bad), desktop.transcripts(name, *[v["port"] for v in map(json.loads, up.values()) if "port" in v], only=only)):
                    known |= new
        while plays:
            s, id, on = plays[0]
            if fails(said[s]) and os.environ.get("HD_PREMISE"):   # a premise asks only whether anything of the change is refused
                plays.pop(0)
                continue
            count = to_play(plays)
            if now == machine(on) and (other := memory.shorter(name, count, kind(on), took)):   # at least one was played since it came
                print(f"the {kind(on)} and the server go, as {memory.called(*memory.of(other))} waits for what they hold with fewer scenarios: the {len(plays)} left are played after", file=sys.stderr, flush=True)
                record()
                return code, other
            plays.pop(0)
            if now and machine(on) != now:   # the next one's memory is this one's: promised before it is free
                record()
                memory.owe(promise, "desktop")
                (mobile if now == "phone" else desktop).stop(name)
                up = {}
            now = machine(on)
            before = desktop.recordings(name) if s in looted | held else set()
            up |= client(name, on, up, promise, count)   # started when a scenario first needs it
            one = subprocess.run([sys.executable, os.path.join(HERE, "verify.py"), f"{s}/{id}@{on}"], env={**os.environ, **up}, stdout=subprocess.PIPE, text=True)
            if s in looted | held:   # the logins it was played in
                logins.setdefault(s, set()).update(desktop.recordings(name) - before)
            said[s] += one.stdout
            tell(one.stdout)
            code = one.returncode or code
            if one.returncode == 1 and not fails(one.stdout):   # it ended on an error of its own: nothing was played
                raise server.Failed(f"verify.py could not play {s}/{id}")
            if one.returncode not in (0, 1):   # what tells why goes with the clients
                said[s] += f"kept: {desktop.unanswered(name, one.stdout)}\n"
                return code, ""
            left.remove(s)
            if s not in {*left, *compared, *looted, *new}:
                over(s, quests)
        record()   # what passed is compared whatever another change failed
        read = [s for s in slugs if s in compared | looted | new]
        passed = [s for s in slugs if not fails(said[s])]
        for s, line in [*beside([s for s in passed if s in compared], list(texts.values()), bad), *ordered([s for s in passed if s in looted], logins, texts, bad), *alike([s for s in passed if s in held], new, logins, texts)]:
            said[s] += line
            tell(line)
            code = 1 if fails(line) else code
        for s in read:
            over(s, quests)
        return code, ""

    def ordered(slugs: list, logins: dict, texts: dict, bad: dict):
        """(change, line) for each change that reads the loot tracker's scripts: whether one was sent before the inventory of its tick."""
        for s in slugs:
            mine = sorted(logins.get(s, ()))   # none: it played on the phone alone, before that was given away
            why = next(filter(None, [*(ab.early(texts[b]) for b in mine if b in texts), *(bad[b] for b in mine if b in bad)]), "")
            if not why and not any(b in texts for b in mine):
                why = "no login of a desktop was seen in its play"
            yield s, f"FAIL verify/loot-order@recording {s}: {why} -> the inventory first, then the loot tracker, as in every official recording\n" if why else f"ok {s} loot-order@recording\n"

    def alike(slugs: list, new: set, logins: dict, texts: dict):
        """(change, line) for each change played on a desktop: what our server said or sent in a login of it another way than every recording that has it."""
        for s in slugs:
            mine = [texts[b] for b in sorted(logins.get(s, ())) if b in texts]
            out, told, held = zip(*(ab.unlike(text, official()) for text in mine)) if mine else ((), (), ())
            for why in dict.fromkeys(w for each in out for w in each):
                yield s, f"FAIL verify/form@recording {s}: {why} -> as a recording has it\n" if s in new else f"live already, unlike the recordings: {s}: {why}\n"
            if mine:
                yield s, f"{s}: of {len(set().union(*told))} texts of {ab.WORDS} words or more told in {len(mine)} logins, {len(set().union(*held))} held to a recording that has them, the others to none\n"

    def beside(slugs: list, ours: list, bad: dict):
        """(change, line) for each recorded option, its scenarios having passed: what our server sent after each recorded option and the acts that follow it, against the official recordings."""
        recorded = {(s, x["id"], op): ids for s in slugs for x, _ in plays_in(s, MODES[0]) for op, ids in x.get("recorded", {}).items()}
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
        tree = server.built(checkout, os.environ.get("HD_LIVE", "HEAD"))
        if not on:
            return 0
        turn = turns(name, passed, files)   # by hand, and of one scenario, nothing is known
        with contextlib.suppress(FileNotFoundError):
            os.remove(failed)
        clear(name)   # what a dead replay of this name left holds the memory this one is to wait for
        code, said = 0, dict.fromkeys(slugs, "")
        for now in sorted({turn.get(s, 1) for s in slugs}):
            ended, new = played([s for s in slugs if turn.get(s, 1) == now], tell, keep)
            code, said = ended or code, said | new
            if code not in (0, 1):
                break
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
