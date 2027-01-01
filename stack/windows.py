"""Windows' programs, launched from WSL (docs/ARCHITECTURE.md "Stack"). A launch may never return, whether Windows runs its program or not: none
is waited for alone. No lock of the machine that others need for a moment is held across one."""
import os
import queue
import re
import subprocess
import threading
import time

from server import Failed

SYS = os.environ.get("WINDOWS_SYSTEM32", "/mnt/c/Windows/System32")
LOOK = 150   # seconds between two looks at a program
IDLE = 0.01   # of a processor, all a program took in them that reads and writes nothing: a JVM that sleeps takes half of it
PROCESSES = 'Get-CimInstance Win32_Process | % { "$($_.ProcessId) $($_.UserModeTime + $_.KernelModeTime) $($_.ReadOperationCount + $_.WriteOperationCount) $($_.CommandLine)" }'


class Lost(Failed):
    """A launch Windows does not end: the host's, never the change's."""


def windows(*a, ok=lambda rc: rc == 0, works: bool = False) -> str:
    """A Windows program's output."""
    r = ran(*a, works=works)
    if not ok(r.returncode):
        raise Failed(f"{os.path.basename(a[0])}: {(r.stderr.strip() or r.stdout.strip())[-300:]}")
    return r.stdout.replace("\r", "")


def ran(*a, works: bool = False, stdin: str = None) -> subprocess.CompletedProcess:
    """A program that ends. One that asks, or that may run twice, is launched again beside those that have not answered, after 1 s, 2, 4 and so on: the
    first answer is taken, and shows that the others' is not to be waited for. works: it does a work that may not run twice; it is Lost by a Look.
    A loaded host's interop can end a launch before Windows runs it (UtilAcceptVsock, accept4 failed): launched again. stdin: what each launch reads there."""
    over, launched, wait = queue.SimpleQueue(), [], LOOK if works else 1

    def ends(p) -> None:
        out, err = p.communicate(stdin)
        over.put((p.returncode, out, err))

    def launch() -> Look:
        p = subprocess.Popen(a, stdin=subprocess.DEVNULL if stdin is None else subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace")
        launched.append(p)
        threading.Thread(target=ends, args=(p,), daemon=True).start()
        return Look(a, p.kill, works)
    look = launch()
    try:
        while True:
            try:
                rc, out, err = over.get(timeout=wait)
            except queue.Empty:
                if not works:
                    launch()
                    wait *= 2
                elif look.lost():
                    raise Lost(f"{os.path.basename(a[0])}: Windows does not end it, and it does no work")
                continue
            if "UtilAcceptVsock" not in err and "accept4 failed" not in err:
                return subprocess.CompletedProcess(a, rc, out, err)
            time.sleep(1)
            look = launch()
    finally:
        for p in launched:
            if p.poll() is None:
                p.kill()   # Windows ends its program with it


def seen(a: list) -> dict:
    """{pid: (seconds of a processor, reads and writes)} of what Windows has of that launch, known by those of its words that no quoting changes."""
    words = [os.path.basename(a[0]), *(x for x in a[1:] if re.fullmatch(r"[\w.:\\/=,+*-]+", x))]
    rows = [x.split(" ", 3) for x in windows(f"{SYS}/WindowsPowerShell/v1.0/powershell.exe", "-NoProfile", "-c", PROCESSES).splitlines()]
    rows = [r for r in rows if len(r) == 4 and all(x.isdecimal() for x in r[:3])]
    if not any(r[3] for r in rows):
        raise Failed("Windows does not say what it runs")
    return {pid: (int(took) / 1e7, int(did)) for pid, took, did, line in rows if all(x in line for x in words) and "Get-CimInstance Win32_Process" not in line}   # not the look itself


class Look:
    """Whether Windows has lost a launch, asked as often as one likes: two looks LOOK s apart found no process of it or, of one that works, the same ones
    and no work done. Its launcher is then killed. works: False of one that runs on, as a client does."""

    def __init__(self, a: list, kill, works: bool = False):
        self.a, self.kill, self.works, self.last, self.at = a, kill, works, None, time.monotonic()

    def lost(self) -> bool:
        if time.monotonic() - self.at < LOOK:
            return False
        last, now, since = self.last, seen(self.a), self.at
        self.last, self.at = now, time.monotonic()
        idle = last is not None and now.keys() == last.keys() and all(
            now[p][1] == last[p][1] and now[p][0] - last[p][0] < IDLE * (self.at - since) for p in now)
        if not idle or now and not self.works:
            return False
        self.kill()
        return True
