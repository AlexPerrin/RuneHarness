"""Room on this machine for what is heavy (docs/ARCHITECTURE.md "Land", "Stack"): a build and a test server start only while the
memory they need is available, else they wait for it, and each is killed at a set size (BUILD, SERVER). With no memory left the machine swaps until nothing on it answers, SSH included."""
import contextlib
import fcntl
import glob
import os
import sys
import threading
import time

SERVER = 4   # GB a test server may take: its container's limit
BUILD = 12   # GB at which a build is killed: past what it needs (Gradle and two Kotlin compilers 6, four test processes 1 each), below the machine's 19


def available() -> float:
    """GB the kernel can give without swapping."""
    with open("/proc/meminfo") as f:
        return next(int(x.split()[1]) for x in f if x.startswith("MemAvailable:")) / 2**20


def place(name: str) -> str:
    d = os.environ.get("HD_SLOTS") or os.path.expanduser("~/.cache/hd")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, name)


def taken(f) -> bool:
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)   # freed when the process dies
        return True
    except BlockingIOError:
        return False


def building() -> int:
    """The builds that run: their slots are held."""
    n = 0
    for path in glob.glob(place("build.*.lock")):
        with open(path, "a") as f:
            n += not taken(f)
    return n


@contextlib.contextmanager
def admitted(what: str, need, enter):
    """Holds the one lock every start is decided under once need() GB are available and enter() agrees; waits outside it."""
    said = False
    while True:
        with open(place("start.lock"), "a") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            short = available() < need()
            if not short and enter():
                yield
                return
        if short and not said:
            print(f"{what} waits for {need()} GB of available memory, {available():.1f} now", file=sys.stderr, flush=True)
            said = True
        time.sleep(1)


def capped(gb: float, unit: str) -> tuple:
    return ("env", f"XDG_RUNTIME_DIR=/run/user/{os.getuid()}", "systemd-run", "--user", "--scope", "-q", f"--unit={unit}", "--slice=app.slice", "-p", f"MemoryMax={int(gb * 2**30)}",
            "-p", "MemorySwapMax=0", "-p", "OOMPolicy=kill")


def ends_stalled(scope: str, over: threading.Event) -> None:
    """Full of live memory a scope can stall at its limit instead of dying: every task in it waited for memory for most of the last
    minute (the kernel's own count), so nothing in it gets on. It is killed whole."""
    while not over.wait(2):
        try:
            with open(os.path.join(scope, "memory.pressure")) as f:
                full = next(float(x.split("avg60=")[1].split()[0]) for x in f if x.startswith("full"))
            if full > 50:
                with open(os.path.join(scope, "cgroup.kill"), "w") as f:
                    f.write("1")
                print(f"{os.path.basename(scope)} stalled at its memory limit: killed", file=sys.stderr, flush=True)
                return
        except OSError:   # not started yet, or ended
            pass


@contextlib.contextmanager
def build(cfg):
    """One of the machine's `builds` slots, the files v9's builds lock too, taken only with `memory` GB available. Yields what its
    command starts with: a scope of its own, all of it killed at BUILD GB, or stalled there, with no swap."""
    with contextlib.ExitStack() as files:
        fs = [files.enter_context(open(place(f"build.{i}.lock"), "a")) for i in range(1, cfg.builds + 1)]
        with admitted("a build", lambda: cfg.memory, lambda: not fs or any(taken(f) for f in fs)):
            pass
        if not cfg.memory:
            yield ()
            return
        me, unit, over = os.getuid(), f"hd-build-{os.getpid()}-{time.monotonic_ns()}", threading.Event()
        threading.Thread(target=ends_stalled, args=(f"/sys/fs/cgroup/user.slice/user-{me}.slice/user@{me}.service/app.slice/{unit}.scope", over), daemon=True).start()
        try:
            yield capped(BUILD, unit)
        finally:
            over.set()


@contextlib.contextmanager
def server(cfg):
    """Around a test server's start, until it is ready and holds its memory: a build that runs may not have grown to its own yet."""
    with admitted("a test server", lambda: SERVER + cfg.memory * building(), lambda: True):
        yield
