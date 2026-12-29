"""Windows' free memory, promised to one client after another in the order of all that waits (docs/ARCHITECTURE.md "Stack", room.queue). A client
starts once what is free, less what others were promised and have not taken yet, is enough for it. A replay is promised its client's before its server is there."""
import contextlib
import fcntl
import os
import sys
import time

from server import Failed   # first: it says where harness/ is
import facts
import room
import store

GB = 2 ** 20   # of the KB Windows counts in
TAKES = {"desktop": 2.0, "phone": 2.9}   # GB, measured once logged in: a desktop's two JVMs, a phone's emulator
SPARE = 1.0   # GB left to Windows
SERVER = 2.0   # GB, the most a server was seen to hold; WSL may have had them from Windows already


def free() -> float:
    import desktop
    said = desktop.windows(f"{desktop.SYS}/WindowsPowerShell/v1.0/powershell.exe", "-NoProfile", "-c", "(Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory")
    if not said.strip().isdecimal():
        raise Failed(f"Windows does not say what memory is free: {said.strip()[-300:]!r}")
    return int(said) / GB


def of(f: str) -> tuple:
    """(kind, server, who) of one that waits."""
    return tuple(room.words(f)[2:5])


def scenarios(f: str) -> int:
    """How many it has to play on its client."""
    return int(room.words(f)[5])


def turns(q: list, there: tuple) -> list:
    """Those of the queue that may start, in order. Of those that wait for the one phone, none while it is there (one it was promised to aside), else the
    one with the fewest scenarios to play on it, standing where the best of them stands: they all wait for it."""
    q = sorted(q, key=lambda f: room.words(f)[0] == "-")   # one that was promised it goes first: its server is up
    phones = [f for f in q if of(f)[0] == "phone" and not (there and room.words(f)[0] == "-")]
    goes = min(phones, key=lambda f: (room.words(f)[0] == "-", scenarios(f)), default="")
    return [goes if of(f)[0] == "phone" else f for f in q if of(f)[0] != "phone" or f in phones[:1]]


def shorter(name: str, left: int) -> str:
    """Who waits for the phone with fewer scenarios to play on it than the replay of that server has left, '' when none does. Its own run's
    is none: that one stays up until its run is over, which waits for this."""
    return next((" as ".join(filter(None, of(f)[1:])) for f in room.queue("memory") if of(f)[0] == "phone" and scenarios(f) < left and name not in facts.checks(of(f)[2] or of(f)[1])), "")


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


def endless(q: list, me: str) -> list:
    """The clients of this one's run, when it is to give up: every client there is waits, through its run, for one in the queue, and of the
    runs that hold one this one's goes last. A build that runs gives memory back too, and so does a replay that waits for nothing."""
    import desktop
    there = up()
    held = {f: [c for c in there if same_run(c, of(f))] for f in q}
    if any(not any(c in x for x in held.values()) for c in there) or me != next((f for f in reversed(q) if held[f]), "") or room.scopes():
        return []
    if {room.words(p)[0] for p in room.queue("promise")} - {room.words(f)[0] for f in q}:
        return []
    runs = {(name, who) for n, name, who, *_ in desktop.every() if desktop.marked(n)}   # `again` leaves the directory of one it ended
    return sorted({c for c in held[me] if c[0] == "phone" or c[1:] in runs})


@contextlib.contextmanager
def locked():
    """One reads and decides at a time."""
    os.makedirs(room.slots(), exist_ok=True)
    with open(os.path.join(room.slots(), "memory.lock"), "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def path(promise: str) -> str:
    return os.path.join(room.slots(), "queue", promise)


def owed(promise: str) -> tuple:
    """(kind, GB) it still stands for: ("", 0) once its client is logged in."""
    try:
        with open(path(promise)) as f:
            kind, gb = f.read().split()
            return kind, float(gb)
    except (FileNotFoundError, ValueError):   # it is over, or its client has its memory
        return "", 0


def owe(promise: str, kind: str = "") -> None:
    """From now on it stands for one more client of that kind, or for none."""
    with locked(), open(path(promise), "w") as f:
        f.write(f"{kind} {TAKES[kind]}" if kind else "")


def unpromised(mine: str = "", but=()) -> float:
    """What Windows has free less what others were promised and have not taken; but: the ids of those that are not counted."""
    return free() - sum(owed(p)[1] for p in room.queue("promise") if p != mine and room.words(p)[0] not in but)


def phone() -> tuple:
    """(server, who) of the one phone, up or promised; () when there is none."""
    import mobile
    return mobile.up() or next((tuple(room.words(p)[1:]) for p in room.queue("promise") if owed(p)[0] == "phone"), ())


def granted(kind: str, name: str, who: str = "", promise: str = "", more: float = 0, plays: int = 1) -> str:
    """The promise, once the memory is there: the one given, whose client is about to start, or a new one. more: GB besides the client's. plays: the
    scenarios it is for. Never inside a build, even where there is memory now: the next time it would wait, and every build behind it."""
    if room.building():
        raise Failed(f"{called(kind, name, who)} is asked for inside a build, which holds the machine's build slot: a client is started after it, by a replay")
    place = os.environ.get("HD_PLACE")
    if not place:   # by hand
        cfg = facts.config()
        place = facts.turn(cfg, facts.changes(cfg), [name.removeprefix("check-"), who], False)
    id, told = room.words(promise)[0] if promise else "-", ""
    with room.queued("memory", id, f"{TAKES[kind] + more:.1f}", kind, name, who, str(plays), place=place) as mine:
        while True:
            with locked():
                me, there = mine(), phone()
                q = room.queue("memory")
                could = turns(q, there)   # one that waits for the phone holds off no desktop
                if there and me not in could:
                    if (who or name) in facts.checks(there[1] or there[0]):   # it would wait for the run that waits for it
                        label = " as ".join(filter(None, there))
                        raise Failed(f"the mobile of {label} is this run's own and one runs at a time: stack/mobile.py stop {label}, then again")
                    why = f"{called('phone', *there)} to end"
                else:
                    first, why = could[0], ""
                    needs, has = float(room.words(first)[1]) + SPARE, unpromised(promise, {room.words(f)[0] for f in q})
                    if has < needs:
                        if clients := endless(q, me):
                            raise Failed(f"Windows has {has:.1f} GB free and {called(*of(first))} needs {needs:.1f}: every client that is up is of a run that waits for memory, "
                                         f"this one's {', '.join(called(*c) for c in clients)} among them: stop what it does not need, then again")
                        why = f"Windows to have {needs:.1f} GB free that nothing was promised" + (f", then {called(*of(first))}" if first != me else "")
                    elif first == me:
                        if not promise:
                            promise = " ".join(["promise", *me.split(" ")[1:7], str(time.monotonic_ns()), name, who])
                            with open(path(promise), "w") as f:
                                f.write(f"{kind} {TAKES[kind] + more}")
                        return promise
            if why and why != told:
                print(f"{called(kind, name, who)} waits for {why}", file=sys.stderr, flush=True)
                told = why
            time.sleep(1)


@contextlib.contextmanager
def promised(kind: str, name: str, who: str = "", more: float = 0, plays: int = 1):
    """Entered once Windows has the memory of a client of that kind, which counts as taken from here on: until it is logged in, or this is left. Yields the promise."""
    promise = granted(kind, name, who, more=more, plays=plays)
    try:
        yield promise
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.remove(path(promise))


@contextlib.contextmanager
def starting(kind: str, name: str, who: str = "", plays: int = 1):
    """Entered once the memory is there; left when the client is logged in, and so has its own. HD_PROMISE: the promise of the replay it is for."""
    if promise := os.environ.get("HD_PROMISE"):
        owe(promise, kind)
        granted(kind, name, who, promise)   # what is not the harness's may have taken it since
        yield
        owe(promise)
    else:
        with promised(kind, name, who, plays=plays):
            yield
