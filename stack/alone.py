#!/usr/bin/env python3
"""The head of a server package as upstream's jobs will see it (docs/ARCHITECTURE.md "Check"), run in its worktree by
`land.py <package> --check`: upstream's gameval jobs (pr-checks.yml), and between them live's own ./check, which upstream's tree does
not hold: its formatting, cache, compile, the touched modules' tests and the boot (format.yml, ci.yml).

$HD_LIVE: the commit whose check is laid over the tree. $HD_BASE: what the head builds on, of upstream main and of open PRs. $HD_UPSTREAM: owner/name.
exit 0 passed · 1 FAIL lines · 75 could not run
"""
import os
import re
import subprocess
import sys
import tempfile

HOST = re.compile(r"Could not resolve all|Could not determine the dependencies|status code (?:429|5\d\d)|Could not (?:GET|HEAD)|Read timed out|Connection (?:reset|refused)"
                  r"|UnknownHostException|[Cc]annot allocate memory|No space left on device|daemon disappeared")   # the machine's or the network's, not the head's
CONFLICT = re.compile(r"(?m)^  (\S+: -?\d+ -> -?\d+ \(.*\))$")
MISSING = "or-cache/build/reports/gamevals/gameval-report.txt"
OUT = "build/check"


def cannot(why: str):
    print(f"could not run: {why}")
    sys.exit(75)


def fail(rows: list):
    print("\n".join(f"FAIL {x}" for x in rows))
    sys.exit(1)


def sh(*cmd, **env) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", env={**os.environ, **env})


def main() -> None:
    live, base = os.environ["HD_LIVE"], os.environ["HD_BASE"]
    os.makedirs(OUT, exist_ok=True)
    with tempfile.TemporaryDirectory() as snapshot:
        r = sh(sys.executable, "tools/scripts/download_gameval_snapshot.py", snapshot, GITHUB_REPOSITORY=os.environ["HD_UPSTREAM"])
        if r.returncode:
            cannot(r.stdout.strip()[-300:])
        r = sh(sys.executable, "tools/scripts/fix_gameval_conflicts.py", "--check", "--max-ids", f"{snapshot}/max-ids.toml")
        if r.returncode == 2:
            fail([f"gamevals/conflict {x} -> give it a number upstream's job leaves alone" for x in CONFLICT.findall(r.stdout) or [r.stdout.strip()[-300:]]])
        if r.returncode:
            cannot(r.stdout.strip()[-300:])

        if subprocess.run(["bash", "-o", "pipefail", "-c", 'git archive "$1" check api/checks | tar x', "-", live]).returncode:
            cannot(f"{live} holds no check to lay over the tree")
        sys.stdout.flush()
        if code := subprocess.run(["./check", "--base", base]).returncode:
            sys.exit(code)

        r = sh("./gradlew", "--console=plain", "--no-daemon", "--build-cache", "--max-workers=4", "-Dorg.gradle.jvmargs=-Xmx1536m", ":or-cache:checkGamevals", "-PfailOnMissing", f"-PbaseGamevalsDir={snapshot}",
               XDG_DATA_HOME=os.path.abspath(f"{OUT}/data"))
        with open(f"{OUT}/references.log", "w") as f:
            f.write(r.stdout)
        if r.returncode:
            if why := HOST.search(r.stdout):
                cannot(f"checkGamevals: {why[0]}")
            report = open(MISSING).read() if os.path.exists(MISSING) else r.stdout[-600:]
            fail([f"gamevals/undefined {' '.join(report.split())[:600]} -> {OUT}/references.log"])


if __name__ == "__main__":
    main()
