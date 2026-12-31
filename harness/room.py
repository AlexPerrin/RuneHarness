"""The machine kept usable (docs/ARCHITECTURE.md "Land"): what waits goes in one order, builds run one a slot, nothing of a build outlives the process that
started it, a build is killed when the whole machine stalls for memory, and none starts while the disk is low. Nothing is
limited in how much it takes."""
import contextlib
import fcntl
import glob
import hashlib
import os
import re
import shutil
import subprocess
import sys
import threading
import time

import store

UNIT = "hd-check"   # -<pid>-<its start tick>-<n>.scope: the process a build belongs to
PRESSURE = "/proc/pressure/memory"


class CouldNotRun(Exception):
    """The host's fault, never the change's: exit 75."""


def low(cfg) -> str:
    """Why no build may start for want of space on the disk that holds them, '' when one may. Under WSL the filesystem a build
    writes to is a file on that disk, and says nothing of what the disk has left."""
    if not cfg.free:
        return ""
    if not os.path.ismount(cfg.disk):   # its directory is there all the same, on the disk that is not asked about
        return f"{cfg.disk}, the disk that holds the builds, is not mounted: no build starts"
    st = os.statvfs(cfg.disk)
    free = st.f_bavail * st.f_frsize
    return f"{free // 10**9} GB free on {cfg.disk}, below {cfg.free}: no build starts" if free < cfg.free * 10**9 else ""


def held(cfg) -> str:
    """The virtual disks on that disk: the size of each, which only a compaction lowers, and what can be written inside before it grows."""
    out = []
    for path, df in cfg.holds.items():
        r = subprocess.run(df, shell=True, capture_output=True, text=True)
        try:
            size = os.path.getsize(os.path.join(cfg.disk, path))
            inside = f"{max(size - int(r.stdout.splitlines()[-1].split()[2]), 0) // 10**9} GB free inside"
            out.append(f"{os.path.basename(path)} {size // 10**9} GB, {inside}")
        except (OSError, ValueError, IndexError):
            out.append(f"{os.path.basename(path)} not read")
    return "; ".join(out)


_held = None   # open until the process ends: closing it would let go of all it holds
_looks = False


def _lock(what: str, how: int) -> None:
    """A lock on one byte of one file for each thing: nothing is left behind for one that is gone."""
    global _held
    if not _held:
        os.makedirs(store.STATE, exist_ok=True)
        _held = open(os.path.join(store.STATE, "images.lock"), "a+")
    fcntl.lockf(_held, how, 1, int(hashlib.sha1(what.encode()).hexdigest()[:15], 16))


def hold(what: str) -> None:
    """This process uses a tree's images, a server or a mobile until it ends, however it ends; a sweep looks then. Asked before
    it is looked for or made: one the sweep is removing is gone by then."""
    global _looks
    if not _looks:
        _looks = True
        store.sweep(os.getpid())
    _lock(what, fcntl.LOCK_SH)


@contextlib.contextmanager
def unheld(what: str):
    """Yields whether no process holds it; none starts to meanwhile."""
    try:
        _lock(what, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        yield False
        return
    try:
        yield True
    finally:
        _lock(what, fcntl.LOCK_UN)


def taken(f) -> bool:
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)   # freed when the process dies
        return True
    except BlockingIOError:
        return False


LAST = "P2 1 1"   # where one stands that land.py did not place (facts.turn): a check of the middle tier nothing waits for


def queue(what: str) -> list:
    """What waits for it, or is recorded under that name, the first to go first: file names, each `<what> <its place> <its process> <words>`. One whose
    process has ended is none."""
    d, out = os.path.join(slots(), "queue"), []
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else ():
        if f.startswith(f"{what} "):
            pid, start = f.split(" ")[5:7]
            if store.pid_start(int(pid)) == int(start):
                out.append(f)
            else:
                with contextlib.suppress(FileNotFoundError):
                    os.remove(f"{d}/{f}")
    return out


def words(f: str) -> list:
    return f.split(" ")[7:]


@contextlib.contextmanager
def queued(what: str, *said, place: str = "", behind: str = ""):
    """In the queue until it is left, however the process ends. Yields what gives its file name there as of now: it stands where the best stands that
    waits for a lock it holds (HD_HOLDS), or a better one would wait for all that goes before this. behind: the file name of one it gave way to: while that
    one waits, this stands no better than right behind it."""
    d, own, at = os.path.join(slots(), "queue"), place or os.environ.get("HD_PLACE") or f"{LAST} {time.time_ns()}", ""
    os.makedirs(d, exist_ok=True)

    def mine() -> str:
        nonlocal at
        best = min([own, *(" ".join(f.split(" ")[1:5]) for x in os.environ.get("HD_HOLDS", "").split() for f in queue(x))])
        ahead = [f for f in queue(what) if behind and f.split(" ")[5:] == behind.split(" ")[5:]]   # by its process and words, as its place may change
        best = max([best, *(" ".join(f.split(" ")[1:5]) + "~" for f in ahead)])
        now = " ".join([what, best, str(os.getpid()), str(store.pid_start(os.getpid())), *said])
        if not at:
            open(f"{d}/{now}", "w").close()
        elif now != at:
            os.rename(f"{d}/{at}", f"{d}/{now}")
        at = now
        return now
    try:
        mine()
        yield mine
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.remove(f"{d}/{at}")


def wait(what: str, free) -> None:
    """Until this is the first that waits for it and free() takes it."""
    with queued(what) as mine:
        while not (mine() == queue(what)[0] and free()):
            time.sleep(1)


def slices() -> str:
    me = os.getuid()
    return f"/sys/fs/cgroup/user.slice/user-{me}.slice/user@{me}.service/app.slice"


def slots() -> str:
    return os.environ.get("HD_SLOTS") or os.path.expanduser("~/.cache/hd")


def owned(pattern: str) -> dict:
    """{path: (pid, start) of the owner} of what is named after a build."""
    return {d: tuple(map(int, os.path.basename(d)[len(UNIT) + 1:].split("-")[:2])) for d in glob.glob(pattern)}


def scopes() -> dict:
    """The builds whose processes run, by cgroup."""
    return owned(f"{slices()}/{UNIT}-*.scope")


def building() -> bool:
    """Whether this process is of a build, so what it waits for the slot waits for too: the kernel's own word, which its children cannot lose."""
    with open("/proc/self/cgroup") as f:
        return f"/{UNIT}-" in f.read()


def kill(scope: str) -> bool:
    """Every process of it, the daemons that left its process group among them."""
    try:
        with open(os.path.join(scope, "cgroup.kill"), "w") as f:
            f.write("1")
        return True
    except OSError:   # it ended
        return False


def sweep() -> list:
    """Kills the builds whose owner is gone: its slot is free, so another would start beside them. Their folders go too."""
    killed = [os.path.basename(d) for d, (pid, start) in scopes().items() if store.pid_start(pid) != start and kill(d)]
    for d, (pid, start) in owned(f"{slots()}/{UNIT}-*.kotlin").items():
        if store.pid_start(pid) != start:
            shutil.rmtree(d, ignore_errors=True)
    return killed


def unused() -> int:
    """Gradle's build cache without what no build has read for two days; how many entries went. A hit moves an entry's read time alone, and
    the kernel writes that at most once a day: one it says was read three days ago was not in the last two. For no moment when a build
    runs: one that finds an entry and cannot open it fails. Gradle's own locks and marks there stay."""
    d, before, n = os.path.join(os.environ.get("GRADLE_USER_HOME") or os.path.expanduser("~/.gradle"), "caches/build-cache-1"), time.time() - 3 * 86400, 0
    for e in os.scandir(d) if os.path.isdir(d) else ():
        with contextlib.suppress(FileNotFoundError):
            if re.match("[0-9a-f]{32}", e.name) and e.stat().st_atime < before:   # its .part and .failed files too
                os.remove(e.path)
                n += 1
    return n


def stalled() -> bool:
    """Every task on the machine waited for memory for most of the last minute, and still does: the kernel's own count."""
    with open(PRESSURE) as f:
        full = next(x for x in f if x.startswith("full"))
    return all(float(full.split(k)[1].split()[0]) > 50 for k in ("avg10=", "avg60="))


def recovers(scope: str, over: threading.Event) -> None:
    while not over.wait(2):
        if stalled() and kill(scope):
            print(f"the machine stalled for memory: {os.path.basename(scope)} is killed, run it again", file=sys.stderr, flush=True)
            return


@contextlib.contextmanager
def build(cfg):
    """One of the machine's `builds` slots, while the disk has room. Yields what its command starts with: a scope of its own,
    killed with all it left, and a folder of its own where its Kotlin daemons write their ports. A killed daemon leaves its file,
    and a build that finds one connects to a port nothing listens on, which under WSL is not refused but hangs."""
    if not cfg.builds:
        if why := low(cfg):
            raise CouldNotRun(why)
        yield ()
        return
    d = slots()
    os.makedirs(d, exist_ok=True)
    with contextlib.ExitStack() as files:
        fs = [files.enter_context(open(os.path.join(d, f"build.{i}.lock"), "a")) for i in range(1, cfg.builds + 1)]   # v9's builds lock them too
        mine = []
        wait("build", lambda: any(taken(f) and not mine.append(f) for f in fs))   # any stops at the first
        sweep()
        rest = [f for f in fs if f not in mine and taken(f)]
        if len(rest) == len(fs) - 1:   # no other build runs, and none starts meanwhile
            unused()
        for f in rest:
            fcntl.flock(f, fcntl.LOCK_UN)
        if why := low(cfg):   # as it is now, after the wait
            raise CouldNotRun(why)
        unit, over = f"{UNIT}-{os.getpid()}-{store.pid_start(os.getpid())}-{time.monotonic_ns()}", threading.Event()
        scope, ports = f"{slices()}/{unit}.scope", f"{d}/{unit}.kotlin"
        os.mkdir(ports)
        # Gradle's client hands its -D to its daemon, where the Kotlin plugin reads this one
        opts = f"{os.environ.get('GRADLE_OPTS', '')} -Dkotlin.daemon.options=runFilesPath={ports}".strip()
        threading.Thread(target=recovers, args=(scope, over), daemon=True).start()
        try:
            yield ("env", f"XDG_RUNTIME_DIR=/run/user/{os.getuid()}", f"GRADLE_OPTS={opts}", "systemd-run", "--user", "--scope", "--collect", "-q", f"--unit={unit}", "--slice=app.slice")
        finally:
            over.set()
            kill(scope)
            shutil.rmtree(ports, ignore_errors=True)
