#!/usr/bin/env python3
"""A library's own build, run in its tree (docs/ARCHITECTURE.md "Land"): Central's on this machine, FileStore's in a JDK 17
container (its Gradle runs on none newer). And RSProt, with our Android module, for the server's tree that names a version of it.

  stack/library.py check <central|filestore>     every module built and tested; exit 0, 1 with a FAIL line each, or 75
  stack/library.py publish <central|filestore>   the tree's commit, left where the server's ./check reads the libraries its stack.lock names
  stack/library.py rsprot                        the RSProt the server's tree it runs in names, left there too: published from the commit of its
                                                 tag android-<version> in $RSPROT (~/src/rsprot), a tag it lacks fetched from its remote `fork`
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

KEPT = os.environ.get("OPENRUNE_CHECK_CACHE") or os.path.expanduser("~/.cache/openrune-check")
FLAGS = ["--console=plain", "--no-daemon", "--continue"]
RSPROT = os.environ.get("RSPROT") or os.path.expanduser("~/src/rsprot")
HOST = re.compile(r"Could not (?:GET|HEAD|resolve|download)|No space left|OutOfMemoryError|Cannot allocate memory|UnknownHostException")   # the machine's or the network's, not the change's


def gradle(key: str, *tasks, hosting="", cwd=None) -> subprocess.CompletedProcess:
    cmd = ["bash", "./gradlew", *FLAGS, *tasks]
    if key == "filestore":
        w, home = os.getcwd(), f"{KEPT}/gradle17"
        os.makedirs(home, exist_ok=True)
        cmd = ["docker", "run", "--rm", "--init", "-u", f"{os.getuid()}:{os.getgid()}", "-e", "HOME=/gradle", "-e", "GRADLE_USER_HOME=/gradle", "-e", f"HOSTING_DIRECTORY={hosting or '/tmp/m2'}",
               "-v", f"{home}:/gradle", "-v", f"{w}:{w}", *(["-v", f"{hosting}:{hosting}"] if hosting else []), "-w", w, "eclipse-temurin:17", *cmd]
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", cwd=cwd)


def fails(out: str) -> list:
    """The FAIL lines of a build that failed: a compiler's error, a test, else the task. None: it is not the change's."""
    if HOST.search(out):
        return []
    tests = re.findall(r"(?m)^(\S.*? > .*?) FAILED$", out)
    errors = re.findall(r"(?m)^e: (?:file://)?(.*)$", out)
    tasks = re.findall(r"(?m)^> Task (\S+) FAILED$", out)
    return [f"FAIL build/compile {x[:300]}" for x in errors] + [f"FAIL test/{x.split(' > ')[0].strip().replace(' ', '')} {x} fails" for x in tests] or [f"FAIL build{x.replace(':', '/')} the task fails" for x in tasks]


def refused(r: subprocess.CompletedProcess) -> int:
    """The exit code of a build that failed, its FAIL lines printed."""
    print(r.stdout[-6000:])
    rows = fails(r.stdout)
    print("\n".join(rows))
    return 1 if rows else 75


def check(key: str) -> int:
    if key == "filestore" and not os.path.isdir("data/cache"):   # its tools' tests read the game's cache, which git ignores: the live server's
        os.makedirs("data/cache")
        subprocess.run(["docker", "cp", "server-of-live:/app/.data/cache/LIVE/.", "data/cache"], check=True, stdout=subprocess.DEVNULL)
    r = gradle(key, "build")
    return refused(r) if r.returncode else 0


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


def read(path: str) -> str:
    try:
        with open(path) as f:
            return f.read()
    except FileNotFoundError:
        return ""


def rsprot() -> int:
    toml = read("gradle/libs.versions.toml")
    version, rev = (re.search(p, toml, re.M) for p in (r'^rsprot = "([^"]+)"', r'"net\.rsprot:osrs-(\d+)-android"'))
    if ".m2-rsprot" not in read("settings.gradle.kts") or not version or not rev:   # it builds with none of ours
        return 0
    version, rev = version[1], rev[1]
    to, tag = f"{KEPT}/rsprot/{version}", f"refs/tags/android-{version}"
    if os.path.isdir(to):
        return 0

    def git(*a):
        return subprocess.run(["git", "-C", RSPROT, *a], capture_output=True, text=True)
    if git("rev-parse", "-q", "--verify", tag).returncode:
        there = git("ls-remote", "--exit-code", "fork", tag)
        if there.returncode == 2:   # the remote answered: it has none
            print(f"FAIL build/rsprot no tag android-{version} in {RSPROT} or its fork -> tag the module's commit that states this version, and push the tag")
            return 1
        if there.returncode or (there := git("fetch", "-q", "fork", f"{tag}:{tag}")).returncode:
            print(f"RSProt {version}: {there.stderr.strip()[-300:]}")
            return 75
    stated = re.search(r'^\s*version = "([^"]+)"', git("show", f"{tag}:build.gradle.kts").stdout, re.M)
    if not stated or stated[1] != version:
        print(f"FAIL build/rsprot the commit of android-{version} states version {stated[1] if stated else 'none'} -> a version is the commit whose build.gradle.kts states it")
        return 1
    os.makedirs(os.path.dirname(to), exist_ok=True)
    new = tempfile.mkdtemp(dir=os.path.dirname(to), prefix="new-")   # whole or not there
    try:
        os.makedirs(f"{new}/src")
        tar = subprocess.run(["git", "-C", RSPROT, "archive", "-o", f"{new}/src.tar", tag], capture_output=True, text=True)
        if tar.returncode or (tar := subprocess.run(["tar", "-x", "-f", f"{new}/src.tar", "-C", f"{new}/src"], capture_output=True, text=True)).returncode:
            print(f"RSProt {version}: {tar.stderr.strip()[-300:]}")
            return 75
        of = f"{new}/src/protocol/osrs-{rev}"
        modules = [m for m in sorted(os.listdir(of) if os.path.isdir(of) else ()) if os.path.exists(f"{of}/{m}/build.gradle.kts")]
        if f"osrs-{rev}-android" not in modules:
            print(f"FAIL build/rsprot the commit of android-{version} holds no osrs-{rev}-android -> the version and the revision the tree names are of one module")
            return 1
        # the revision's modules and what they need, none of the other revisions'
        tasks = [f"{p}:publishToMavenLocal" for p in ("", ":buffer", ":protocol", ":crypto", ":compression", ":haproxy", *(f":protocol:osrs-{rev}:{m}" for m in modules))]
        r = gradle("rsprot", "-Dorg.gradle.jvmargs=-Xmx3g", f"-Dmaven.repo.local={new}/m2", "-x", "test", *tasks, cwd=f"{new}/src")
        if r.returncode:
            return refused(r)
        try:
            os.rename(f"{new}/m2", to)
        except OSError:   # another check published it meanwhile
            if not os.path.isdir(to):
                raise
        return 0
    finally:
        shutil.rmtree(new, ignore_errors=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["rsprot"]:
        sys.exit(rsprot())
    if len(sys.argv) != 3 or sys.argv[1] not in ("check", "publish") or sys.argv[2] not in ("central", "filestore"):
        sys.exit(__doc__)
    sys.exit({"check": check, "publish": publish}[sys.argv[1]](sys.argv[2]))
