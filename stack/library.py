#!/usr/bin/env python3
"""A library's own build, run in its tree (docs/ARCHITECTURE.md "Land"): Central's on this machine, FileStore's in a JDK 17
container (its Gradle runs on none newer).

  stack/library.py check <central|filestore>     every module built and tested; exit 0, 1 with a FAIL line each, or 75
  stack/library.py publish <central|filestore>   the tree's commit, left where the server's ./check reads the libraries its stack.lock names
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

KEPT = os.environ.get("OPENRUNE_CHECK_CACHE") or os.path.expanduser("~/.cache/openrune-check")
FLAGS = ["--console=plain", "--no-daemon", "--continue"]
HOST = re.compile(r"Could not (?:GET|HEAD|resolve|download)|No space left|OutOfMemoryError|Cannot allocate memory|UnknownHostException")   # the machine's or the network's, not the change's


def gradle(key: str, *tasks, hosting="") -> subprocess.CompletedProcess:
    cmd = ["bash", "./gradlew", *FLAGS, *tasks]
    if key == "filestore":
        w, home = os.getcwd(), f"{KEPT}/gradle17"
        os.makedirs(home, exist_ok=True)
        cmd = ["docker", "run", "--rm", "--init", "-u", f"{os.getuid()}:{os.getgid()}", "-e", "HOME=/gradle", "-e", "GRADLE_USER_HOME=/gradle", "-e", f"HOSTING_DIRECTORY={hosting or '/tmp/m2'}",
               "-v", f"{home}:/gradle", "-v", f"{w}:{w}", *(["-v", f"{hosting}:{hosting}"] if hosting else []), "-w", w, "eclipse-temurin:17", *cmd]
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")


def fails(out: str) -> list:
    """The FAIL lines of a build that failed: a compiler's error, a test, else the task. None: it is not the change's."""
    if HOST.search(out):
        return []
    tests = re.findall(r"(?m)^(\S.*? > .*?) FAILED$", out)
    errors = re.findall(r"(?m)^e: (?:file://)?(.*)$", out)
    tasks = re.findall(r"(?m)^> Task (\S+) FAILED$", out)
    return [f"FAIL build/compile {x[:300]}" for x in errors] + [f"FAIL test/{x.split(' > ')[0].strip().replace(' ', '')} {x} fails" for x in tests] or [f"FAIL build{x.replace(':', '/')} the task fails" for x in tasks]


def check(key: str) -> int:
    if key == "filestore" and not os.path.isdir("data/cache"):   # its tools' tests read the game's cache, which git ignores: the live server's
        os.makedirs("data/cache")
        subprocess.run(["docker", "cp", "server-of-live:/app/.data/cache/LIVE/.", "data/cache"], check=True, stdout=subprocess.DEVNULL)
    r = gradle(key, "build")
    if not r.returncode:
        return 0
    print(r.stdout[-6000:])
    rows = fails(r.stdout)
    print("\n".join(rows))
    return 1 if rows else 75


def publish(key: str) -> int:
    head = subprocess.run(["git", "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
    to = f"{KEPT}/{key}/{head}"
    if os.path.isdir(to):
        return 0
    os.makedirs(os.path.dirname(to), exist_ok=True)
    if key == "central":   # the server's build includes its source
        return subprocess.run(["git", "worktree", "add", "-q", "-f", "--detach", to, head]).returncode and 75
    new = tempfile.mkdtemp(dir=os.path.dirname(to), prefix="new-")   # whole or not there
    try:
        r = gradle(key, "publish", "-x", "test", hosting=new)
        if r.returncode or not os.path.isdir(f"{new}/dev/or2"):
            print(r.stdout[-3000:])
            return 75
        os.chmod(new, 0o755)
        os.rename(new, to)
        return 0
    finally:
        shutil.rmtree(new, ignore_errors=True)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("check", "publish") or sys.argv[2] not in ("central", "filestore"):
        sys.exit(__doc__)
    sys.exit({"check": check, "publish": publish}[sys.argv[1]](sys.argv[2]))
