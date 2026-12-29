"""A client starts once Windows has the memory for it (docs/ARCHITECTURE.md "Stack"), one start at a time: the next one reads what
the one before has left. Its queue is a directory, each start in it a file whose name says all: its rank, when it came, its
process, its kind, its server and who it was started as. One whose process has ended counts for nothing."""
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
STARTS, LANDS, WAITS = "012"   # the ranks: one that starts, then a landing's, then any other, each in the order they came


def free() -> float:
    import desktop
    said = desktop.windows(f"{desktop.SYS}/WindowsPowerShell/v1.0/powershell.exe", "-NoProfile", "-c", "(Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory")
    if not said.strip().isdecimal():
        raise Failed(f"Windows does not say what memory is free: {said.strip()[-300:]!r}")
    return int(said) / GB


def queue(d: str) -> list:
    """The file names of the starts whose process lives, the first to go first."""
    out = []
    for f in sorted(os.listdir(d)):
        _, _, pid, start, *_ = f.split(" ")
        if store.pid_start(int(pid)) == int(start):
            out.append(f)
        else:
            with contextlib.suppress(FileNotFoundError):
                os.remove(f"{d}/{f}")
    return out


def of(f: str) -> tuple:
    """(kind, server, who) of a start in the queue."""
    return tuple(f.split(" ")[4:])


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
    """The clients of this start's run, when it is to give up: every client there is waits, through its run, for a start in the
    queue, and of the runs that hold one this start's came last. A build that runs gives memory back too."""
    import desktop
    there = up()
    held = {f: [c for c in there if same_run(c, of(f))] for f in q}
    if any(not any(c in x for x in held.values()) for c in there) or me != next((f for f in reversed(q) if held[f]), "") or room.scopes():
        return []
    runs = {(name, who) for n, name, who, *_ in desktop.every() if desktop.marked(n)}   # `again` leaves the directory of one it ended
    return sorted({c for c in held[me] if c[0] == "phone" or c[1:] in runs})


@contextlib.contextmanager
def starting(kind: str, name: str, who: str = ""):
    """Entered once the memory is there and no other client is starting; left when this one is logged in, and so has its own."""
    d = os.path.join(room.slots(), "starts")
    os.makedirs(d, exist_ok=True)
    rank = LANDS if os.environ.get("HD_LANDING") else WAITS
    me = f"{rank} {time.time_ns()} {os.getpid()} {store.pid_start(os.getpid())} {kind} {name} {who}"
    open(f"{d}/{me}", "w").close()
    told = ""
    try:
        while True:
            with open(f"{d}.lock", "a") as turn:   # one reads and decides at a time
                fcntl.flock(turn, fcntl.LOCK_EX)
                q = queue(d)
                first, why = q[0], ""
                if first[0] == STARTS:
                    why = f"{called(*of(first))} to be logged in"
                else:
                    needs, has = TAKES[of(first)[0]] + SPARE, free()
                    if has < needs:
                        if mine := endless(q, me):
                            raise Failed(f"Windows has {has:.1f} GB free and {called(*of(first))} needs {needs:.1f}: every client that is up is of a run that waits for memory, "
                                         f"this one's {', '.join(called(*c) for c in mine)} among them: stop what it does not need, then again")
                        why = f"Windows to have {needs:.1f} GB free" + (f", then {called(*of(first))}" if first != me else "")
                    elif first == me:
                        os.rename(f"{d}/{me}", f"{d}/{(now := STARTS + me[1:])}")
                        me = now
                        break
            if why and why != told:
                print(f"{called(kind, name, who)} waits for {why}", file=sys.stderr, flush=True)
                told = why
            time.sleep(1)
        yield
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.remove(f"{d}/{me}")
