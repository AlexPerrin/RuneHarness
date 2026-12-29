#!/usr/bin/env python3
"""The Kotlin of a commit formatted as upstream's Formatting job wants it (docs/ARCHITECTURE.md "Land"), with no Gradle: spotless
hands each file to ktlint, so ktlint itself is run, in one small JVM.

  stack/ktlint.py <commit> <settings> <file>...   run in a clone. Prints the tree of <commit> with those of the files that spotless reads
                                                  formatted, by the ktlint version and the .editorconfig files of the commit <settings>
exit 0 · 75 could not run. What ktlint cannot read is left as it is: the build says why
"""
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import urllib.request

KEPT = os.environ.get("OPENRUNE_CHECK_CACHE") or os.path.expanduser("~/.cache/openrune-check")
MAVEN = os.environ.get("MAVEN_CENTRAL") or "https://repo1.maven.org/maven2"
READ = re.compile(r"(^|/)src/.*\.kts?$")   # spotless's target: the Kotlin source sets
FOUND = re.compile(r"(?m)^\S.*:\d+:\d+: ")   # what ktlint could not put right


def cannot(why: str):
    print(f"could not run: {why}")
    sys.exit(75)


def git(*args, ok=(0,), **env) -> str:
    r = subprocess.run(["git", *args], capture_output=True, text=True, env={**os.environ, **env})
    if r.returncode not in ok:
        cannot(f"git {args[0]}: {r.stderr.strip()[-300:]}")
    return r.stdout


def jar(settings: str) -> str:
    """The ktlint that commit's build names, downloaded once a version."""
    named = set(re.findall(r'\bktlint\("([\w.-]+)"\)', git("grep", "-h", "ktlint(", settings, "--", "*.gradle.kts", ok=(0, 1))))
    if len(named) != 1:
        cannot(f"the build files of {settings[:9]} name {len(named)} versions of ktlint, not one: {' '.join(sorted(named))}")
    version = named.pop()
    path = f"{KEPT}/ktlint/{version}.jar"
    if not os.path.exists(path):
        url = f"{MAVEN}/com/pinterest/ktlint/ktlint-cli/{version}/ktlint-cli-{version}-all.jar"
        try:
            with urllib.request.urlopen(url, timeout=60) as r, urllib.request.urlopen(f"{url}.sha256", timeout=60) as s:
                data, digest = r.read(), s.read().decode().split()[0]
        except (OSError, IndexError) as e:
            cannot(f"{url}: {e}")
        if hashlib.sha256(data).hexdigest() != digest:
            cannot(f"{url} is not what its .sha256 says")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=os.path.dirname(path), delete=False) as f:
            f.write(data)
        os.rename(f.name, path)
    return path


def main() -> None:
    commit, settings, *files = sys.argv[1:]
    files = [f for f in files if READ.search(f)]
    if not files:
        print(git("rev-parse", f"{commit}^{{tree}}").strip())
        return
    with tempfile.TemporaryDirectory() as d:
        at = {"GIT_WORK_TREE": f"{d}/tree", "GIT_INDEX_FILE": f"{d}/index", "GIT_DIR": git("rev-parse", "--absolute-git-dir").strip()}
        os.mkdir(at["GIT_WORK_TREE"])
        git("read-tree", settings, **at)
        git("checkout-index", "-q", "--", *[f for f in git("ls-files", **at).splitlines() if os.path.basename(f) == ".editorconfig"], **at)
        git("read-tree", commit, **at)
        git("checkout-index", "-q", "--", *files, **at)
        r = subprocess.run(["java", "-Xmx512m", "-XX:+UseSerialGC", "-jar", jar(settings), "--format", "--relative", "--log-level=error"],   # every Kotlin file under the folder
                           cwd=at["GIT_WORK_TREE"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
        if r.returncode and not (r.returncode == 1 and FOUND.search(r.stdout)):
            cannot(f"ktlint: exit {r.returncode} {r.stdout.strip()[-300:]}")
        git("add", "--", *files, **at)
        print(git("write-tree", **at).strip())


if __name__ == "__main__":
    main()
