"""Windows' free memory, promised to one client after another in the order of all that waits (docs/ARCHITECTURE.md "Stack", room.queue). A client
starts once what is free, less what others were promised and have not taken yet, is enough for it. A replay is promised its client's before its server is there."""
import contextlib
import fcntl
import os
import sys
import time

import server   # first: it says where harness/ is
import facts
import room
import store
import windows
import wsl
from server import Failed

GB = 2 ** 20   # of the KB Windows counts in
TAKES = {"desktop": 2.0, "phone": 2.9}   # GB, measured once logged in: a desktop's two JVMs, a phone's emulator
SPARE = 1.0   # GB left to Windows
UP = "up"   # in place of a promise's id: none was made, and its server is up for it
SERVER = 2.0   # GB, the most a server was seen to hold; WSL may have had them from Windows already


def free() -> float:
    said = windows.windows(f"{windows.SYS}/WindowsPowerShell/v1.0/powershell.exe", "-NoProfile", "-c", "(Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory")
    if not said.strip().isdecimal():
        raise Failed(f"Windows does not say what memory is free: {said.strip()[-300:]!r}")
    return int(said) / GB


def takes(kind: str, also: str = "") -> float:
    """GB of a client of that kind, and of the one that plays beside it."""
    return TAKES[kind] + TAKES.get(also, 0)


def of(f: str) -> tuple:
    """(kind, server, who) of one that waits."""
    return tuple(room.words(f)[2:5])


def scenarios(f: str) -> int:
    """How many it has to play on its client."""
    return int(room.words(f)[5])


def turns(q: list, there: tuple) -> list:
    """Those of the queue that may start, in order. Of those that wait for the one phone, none while it is there (one it was promised to aside), else the
    one with the fewest scenarios to play on it, standing where the best of them stands: they all wait for it."""
    q = sorted(q, key=lambda f: room.words(f)[0] == "-")   # one whose server is up goes first, promised it or not: the others wait for what that holds
    phones = [f for f in q if of(f)[0] == "phone" and not (there and room.words(f)[0] in ("-", UP))]
    goes = min(phones, key=lambda f: (room.words(f)[0] == "-", scenarios(f)), default="")
    return [goes if of(f)[0] == "phone" else f for f in q if of(f)[0] != "phone" or f in phones[:1]]


def needs(f: str) -> float:
    """GB that are to be free for it to start."""
    return float(room.words(f)[1]) + SPARE


def shorter(name: str, left: int, kind: str, took: float) -> str:
    """The first of the queue, its file name, where it waits for what the replay of that server holds, a client of that kind and the GB its server took of
    Windows', and has fewer scenarios to play than that has left; '' else. One of its own run is none: it stays up until its run is over, which
    waits for this; nor is one on its server, which would go."""
    asked, q = written(), room.queue("memory")
    first = next(iter(turns(q, () if kind == "phone" else phone())), "")
    if not first or scenarios(first) >= left or name == of(first)[1] or same_run(of(first), ("", name, "")):
        return ""
    has = unpromised(but={room.words(f)[0] for f in q})
    waits = kind == of(first)[0] == "phone" or has < needs(first)   # else it is about to start
    return first if waits and has + TAKES[kind] + took >= needs(first) and asked == written() else ""   # what changed meanwhile is read before the next scenario


def called(kind: str, name: str, who: str) -> str:
    return f"the {kind} of {name}" + f" as {who}" * bool(who)


def up() -> list:
    """(kind, server, who) of each client there is."""
    import desktop
    import mobile
    phone = mobile.up()
    return [("desktop", name, who) for _, name, who, *_ in desktop.every()] + ([("phone", *phone)] if phone else [])


def same_run(client: tuple, start: tuple) -> bool:
    """Whether that client goes only once that start is over: its run's own, or that of the run whose check it is."""
    (_, name, who), (_, server, by) = client, start
    return (by or server) in {who or name, *facts.checks(who or name)}


def runs(client: tuple) -> bool:
    """Whether it does: `again` leaves the directory of a desktop it ended."""
    import desktop
    return client[0] == "phone" or any(desktop.marked(n) for n, name, who, *_ in desktop.every() if (name, who) == client[1:])


def endless(q: list, me: str) -> list:
    """The clients of this one's run, when it is to give up: every client there is waits, through its run, for one in the queue, and of the
    runs that hold one this one's goes last. A build that runs gives memory back too, and so does a replay that waits for nothing."""
    there = up()
    held = {f: [c for c in there if same_run(c, of(f))] for f in q}
    if any(not any(c in x for x in held.values()) for c in there) or me != next((f for f in reversed(q) if held[f]), "") or room.scopes():
        return []
    if {room.words(p)[0] for p in room.queue("promise")} - {room.words(f)[0] for f in q}:
        return []
    return sorted(set(held[me]))


@contextlib.contextmanager
def locked():
    """One reads and decides at a time, by files alone: Windows is asked before, as an answer may never come."""
    os.makedirs(room.slots(), exist_ok=True)
    with open(os.path.join(room.slots(), "memory.lock"), "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def path(promise: str) -> str:
    return os.path.join(room.slots(), "queue", promise)


def owed(promise: str) -> tuple:
    """(kind, GB, the kind that starts beside it or "") it still stands for: ("", 0, "") once its clients are logged in."""
    try:
        with open(path(promise)) as f:
            kind, gb, *also = f.read().split()
            return kind, float(gb), "".join(also)
    except (FileNotFoundError, ValueError):   # it is over, or its client has its memory
        return "", 0, ""


def owe(promise: str, kind: str = "", also: str = "") -> None:
    """From now on it stands for one more client of that kind, and one beside it, or for none."""
    with locked(), open(path(promise), "w") as f:
        f.write(f"{kind} {takes(kind, also)} {also}".strip() if kind else "")


def fits(promise: str) -> bool:
    """Whether what it still stands for is there now: what is not the harness's may have taken it since."""
    while True:
        asked, has = written(), unpromised(promise)
        if asked == written():
            return has >= owed(promise)[1] + SPARE


def written() -> list:
    """When each promise, and the queue they are in, was last written: as it was, none was made, changed or left since."""
    out = []
    for p in (*room.queue("promise"), ""):
        with contextlib.suppress(FileNotFoundError):
            out.append((p, os.stat(path(p)).st_mtime_ns))
    return out


def unpromised(mine: str = "", but=(), has: float | None = None) -> float:
    """What Windows has free, asked now or said by `has`, less what others were promised and have not taken; but: the ids of those that are not counted."""
    return (free() if has is None else has) - sum(owed(p)[1] for p in room.queue("promise") if p != mine and room.words(p)[0] not in but)


def phone() -> tuple:
    """(server, who) of the one phone, up or promised; () when there is none."""
    import mobile
    return mobile.up() or next((tuple(room.words(p)[1:]) for p in room.queue("promise") if owed(p)[0] == "phone"), ())


def granted(kind: str, name: str, who: str = "", promise: str = "", more: float = 0, plays: int = 1, behind: str = "", also: str = "") -> str:
    """The promise, once the memory is there: the one given, whose client is about to start, or a new one. more: GB besides the client's. plays: the
    scenarios it is for. behind: whom it gave way to. also: the kind that plays beside it, whose memory is promised with its own. Never inside a build, even where there is memory now: the next time it would wait, and every build behind it."""
    if room.building():
        raise Failed(f"{called(kind, name, who)} is asked for inside a build, which holds the machine's build slot: a client is started after it, by a replay")
    place = os.environ.get("HD_PLACE")
    if not place:   # by hand
        cfg = facts.config()
        place = facts.turn(cfg, facts.changes(cfg), [name.removeprefix("check-"), who], False)
    id = room.words(promise)[0] if promise else UP if server.labels(name).get("hd.owner") else "-"
    told, asked, says, wants, asks = "", [], 0.0, takes(kind, also) + more, wsl.Asks()
    with room.queued("memory", id, f"{wants:.1f}", kind, name, who, str(plays), place=place, behind=behind) as mine:
        while True:
            clients, old, short = [], False, 0.0
            with locked():
                me, there = mine(), phone()
                q = room.queue("memory")
                could = turns(q, there)   # one that waits for the phone holds off no desktop
                if there and me not in could:
                    if (who or name) in facts.checks(there[1] or there[0]):   # it would wait for the run that waits for it
                        label = " as ".join(filter(None, there))
                        raise Failed(f"the mobile of {label} is this run's own and one runs at a time: stack/mobile.py stop {label}, then again")
                    why = f"{called('phone', *there)} to end"
                elif old := asked != written():   # what Windows said may be from before a client took its memory, whose promise is gone
                    why = ""
                else:
                    first, why = could[0], ""
                    has = unpromised(promise, {room.words(f)[0] for f in q}, says)
                    if has < needs(first):
                        clients, short = endless(q, me), needs(first) - has
                        why = f"Windows to have {needs(first):.1f} GB free that nothing was promised" + (f", then {called(*of(first))}" if first != me else "")
                    elif first == me:
                        if not promise:
                            promise = " ".join(["promise", *me.split(" ")[1:7], str(time.monotonic_ns()), name, who])
                            with open(path(promise), "w") as f:
                                f.write(f"{kind} {wants} {also}".strip())
                        return promise
            if old:
                asked = written()
                says = free()
                continue
            if why and why != told:
                print(f"{called(kind, name, who)} waits for {why}" + (f": it has {has:.1f}" if short else ""), file=sys.stderr, flush=True)
                told = why
            if short and (first == me or clients) and (gave := asks.more(short, has)):
                print(f"{called(kind, name, who)}: WSL gives Windows {gave:.1f} GB back, of files it held", file=sys.stderr, flush=True)
            if asks.held is not None and (clients := [c for c in clients if runs(c)]):   # WSL has nothing more to give either
                raise Failed(f"Windows has {has:.1f} GB free and {called(*of(first))} needs {needs(first):.1f}: every client that is up is of a run that waits for memory, "
                             f"this one's {', '.join(called(*c) for c in clients)} among them: stop what it does not need, then again")
            time.sleep(1)
            asked = []


@contextlib.contextmanager
def promised(kind: str, name: str, who: str = "", more: float = 0, plays: int = 1, behind: str = "", also: str = ""):
    """Entered once Windows has the memory of a client of that kind, which counts as taken from here on: until it is logged in, or this is left. Yields the promise."""
    promise = granted(kind, name, who, more=more, plays=plays, behind=behind, also=also)
    try:
        yield promise
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.remove(path(promise))


@contextlib.contextmanager
def starting(kind: str, name: str, who: str = "", plays: int = 1):
    """Entered once the memory is there; left when the client is logged in, and so has its own. HD_PROMISE: the promise of the replay it is for, which
    has HD_PLAYS scenarios left."""
    if promise := os.environ.get("HD_PROMISE"):
        now, _, also = owed(promise)
        also = also if now == kind else ""
        owe(promise, kind, also)
        import mobile
        if kind == "phone" or mobile.up() != tuple(room.words(promise)[1:]):   # one beside its replay's phone takes what it was promised (`fits`, before): it holds that phone, so waits for nothing
            granted(kind, name, who, promise, plays=int(os.environ.get("HD_PLAYS", plays)), also=also)   # what is not the harness's may have taken it since
        yield
        owe(promise, also)
    else:
        with promised(kind, name, who, plays=plays):
            yield
