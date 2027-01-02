"""What WSL holds and does not need goes back to Windows, by the kernel's own means: no root, no limit, no restart. Windows counts as used each page WSL
once wrote to, file cache too, until the kernel hands it back, and it hands back free memory only in pieces (docs/ARCHITECTURE.md "Stack")."""
import contextlib
import mmap
import os

import room

GB = 2 ** 30
HUGE = 2 * 2 ** 20   # bytes of the largest page a process may ask for, so the largest piece the kernel is made to put together
KEEP = 2.0   # GB of file cache that stays: a build beside reads its files again from it
ROOM = 1.0   # GB of WSL that stay free while pages are held, so the kernel never has to swap or drop anything for them
LENDS = 1.0   # GB Windows keeps while it lends the pages that are held


def read(path: str) -> str:
    with open(path) as f:
        return f.read()


def group() -> str:
    """The cgroup of all this user runs, which the user's own systemd may ask to let go of memory."""
    return os.path.dirname(room.slices())


def cache() -> float:
    """GB of files it holds."""
    said = dict(l.split() for l in read(f"{group()}/memory.stat").splitlines())
    return (int(said["active_file"]) + int(said["inactive_file"])) / GB


def pieces(size: int = 0) -> float:
    """GB that are free in pieces of that many bytes or more; 0: of those the kernel hands back to Windows."""
    size = size or mmap.PAGESIZE << int(read("/sys/module/page_reporting/parameters/page_reporting_order"))
    return sum(int(n) * (mmap.PAGESIZE << order) for l in read("/proc/buddyinfo").splitlines() for order, n in enumerate(l.split()[4:]) if mmap.PAGESIZE << order >= size) / GB


def kb(path: str, name: str) -> float:
    return int(next(l.split()[1] for l in read(path).splitlines() if l.startswith(f"{name}:"))) * 1024 / GB


def drop(gb: float) -> None:
    """That much of the files it holds, and of nothing a process wrote to memory."""
    with contextlib.suppress(OSError), open(f"{group()}/memory.reclaim", "w") as f:   # EAGAIN: less than that could go
        f.write(f"{int(gb * GB)} swappiness=0")


def join(gb: float) -> None:
    """Free memory in scattered pages becomes pieces: the kernel moves what lies between as a process takes that much in the largest pages, which are let go at once."""
    def held() -> float:
        return kb("/proc/self/smaps_rollup", "AnonHugePages")
    taken, before = [], held()
    try:
        while held() - before < gb and kb("/proc/meminfo", "MemFree") > ROOM:
            had = held()
            taken.append(m := mmap.mmap(-1, 64 * HUGE, mmap.MAP_PRIVATE | mmap.MAP_ANONYMOUS))
            m.madvise(mmap.MADV_HUGEPAGE)
            for at in range(0, len(m), HUGE):
                m[at] = 1   # one byte has the whole page, or a small one where the kernel finds none
            if held() <= had:
                return
    finally:
        for m in taken:
            m.close()


def back(gb: float, free: float) -> float:
    """GB more that are on their way to Windows, which lacks `gb` and has `free`. Both steps, as neither does it alone: dropped files leave scattered pages, and there is
    nothing to join where little is free. What is in the largest pieces already is taken first, so lent by Windows until all is let go."""
    had = pieces()
    if (more := min(gb, cache() - KEEP)) > 0:
        drop(more)
    if (lent := pieces(HUGE)) <= free - LENDS:
        join(lent + gb)
    return pieces() - had


class Asks:
    """Those of one start, while it waits: the next only once Windows has what the last gave, its free memory rising no more, and after one that gave nothing only once WSL holds a GB more of files."""
    def __init__(self):
        self.seen, self.held = float("inf"), None   # held: the GB of files there were as it gave nothing

    def more(self, gb: float, free: float) -> float:
        if self.seen is None or free > self.seen + 0.05:
            self.seen = free
            return 0
        if self.held is not None and cache() < self.held + 1:
            return 0
        gave, self.seen = back(gb, free), None
        self.held = None if gave > 0.1 else cache()
        return max(gave, 0)
