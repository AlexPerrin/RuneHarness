"""A server package's head under upstream's jobs (stack/alone.py), over fakes of upstream's tools and of gradle."""
import os
import subprocess
import sys

from tests.sandbox import ROOT, Sandbox, sh

DOWNLOAD = """import os, sys
if os.path.exists(os.environ["SANDBOX"] + "/offline"): sys.exit("Could not download gamevals-243")
assert os.environ["GITHUB_REPOSITORY"] == "Up/server"
os.makedirs(sys.argv[1], exist_ok=True); open(sys.argv[1] + "/max-ids.toml", "w").write("")
"""
CONFLICTS = """import os, sys
assert "--check" in sys.argv and os.path.exists(sys.argv[-1])
if os.path.exists("clash"):
    print("Gameval reassignments (1):\\n  obj.mine: 7 -> 65535 (reserved)\\nWould update 1 file(s):\\n  content/a/gamevals.toml"); sys.exit(2)
"""
GRADLEW = """#!/bin/sh
[ -e slow ] && { echo "Received status code 429 from server"; exit 1; }
[ -e undefined ] || exit 0
mkdir -p or-cache/build/reports/gamevals; echo "Main.kt:4 obj.nothing" > or-cache/build/reports/gamevals/gameval-report.txt; exit 1
"""


class Alone(Sandbox):
    def setUp(self):
        super().setUp()
        base = self.git("server", "rev-parse", "HEAD")
        (self.server / "api/checks").mkdir(parents=True)
        (self.server / "api/checks/lint.py").write_text("")
        self.git("server", "add", ".")
        self.git("server", "commit", "-qm", "live: its check")
        self.env |= {"HD_LIVE": self.git("server", "rev-parse", "HEAD"), "HD_UPSTREAM": "Up/server"}
        self.w = self.d / "head"
        self.git("server", "worktree", "add", "-q", "--detach", self.w, base)
        sh(self.w, "git", "rm", "-q", "check", env=self.env)   # upstream's tree has none
        (self.w / "tools/scripts").mkdir(parents=True)
        for name, text in {"tools/scripts/download_gameval_snapshot.py": DOWNLOAD, "tools/scripts/fix_gameval_conflicts.py": CONFLICTS, "gradlew": GRADLEW}.items():
            (self.w / name).write_text(text)
        (self.w / "gradlew").chmod(0o755)
        sh(self.w, "git", "add", ".", env=self.env)
        sh(self.w, "git", "commit", "-qm", "upstream", env=self.env)
        self.env |= {"HD_BASE": sh(self.w, "git", "rev-parse", "HEAD", env=self.env), "HD_TREE": "head"}

    def alone(self, *there):
        for f in there:
            (self.w / f).write_text("")
        r = subprocess.run([sys.executable, str(ROOT / "stack/alone.py")], cwd=self.w, env=self.env, capture_output=True, text=True)
        for f in there:
            os.remove(self.w / f)
        return r.returncode, r.stdout

    def test_lives_check_and_upstreams_gameval_jobs_each_decide(self):
        self.assertEqual(self.alone(), (0, ""))
        self.assertEqual((self.d / "checked").read_text(), "head\n")   # live's check ran in a tree that holds none
        code, out = self.alone("clash")
        self.assertEqual((code, out.split(" -> give")[0]), (1, "FAIL gamevals/conflict obj.mine: 7 -> 65535 (reserved)"))
        self.assertEqual((self.d / "checked").read_text(), "head\n", "refused before anything is built")
        self.assertEqual(self.alone("BAD"), (1, "FAIL lint/bad BAD exists -> delete it\n"))
        code, out = self.alone("undefined")
        self.assertEqual((code, out.split(" -> ")[0]), (1, "FAIL gamevals/undefined Main.kt:4 obj.nothing"))

    def test_a_host_or_a_download_that_failed_says_nothing_about_the_head(self):
        self.assertEqual(self.alone("down")[0], 75)
        self.assertEqual(self.alone("slow")[0], 75)
        (self.d / "offline").write_text("")
        self.assertEqual(self.alone()[0], 75)
