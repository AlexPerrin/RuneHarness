"""tracks/client/progress.py --units, the whole program: clones whose checkout and local branch are behind what is live."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROGRESS = Path(__file__).resolve().parents[1] / "tracks/client/progress.py"
KOTLIN = "protocol/osrs-243/osrs-243-android/src/main/kotlin/net/rsprot/protocol/android/"


class ClientUnits(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name)

    def git(self, repo, *a):
        return subprocess.run(["git", "-c", "user.name=dev", "-c", "user.email=dev@example.invalid", *a], cwd=self.d / repo, check=True, capture_output=True, text=True).stdout.strip()

    def commit(self, repo, files):
        for path, text in files.items():
            (self.d / repo / path).parent.mkdir(parents=True, exist_ok=True)
            (self.d / repo / path).write_text(text)
        if not (self.d / repo / ".git").exists():
            self.git(repo, "init", "-q", "-b", "staging", ".")
        self.git(repo, "add", "-A")
        self.git(repo, "commit", "-qm", "c")
        return self.git(repo, "rev-parse", "HEAD")

    def test_the_units_are_those_of_the_live_commits_whatever_the_checkouts_hold(self):
        client = lambda state: {"docs/plugin-host.md": f"## Core plugin status\n| Agility | {state} |\n"}
        toml = lambda v: {"gradle/libs.versions.toml": f'rsprot = "{v}"\na = {{ module = "net.rsprot:osrs-243-android" }}\n'}
        prot = lambda name: {KOTLIN + "AndroidGameServerProt.kt": f"// 1 entries\n    {name}(0, 1),\n", KOTLIN + "AndroidGameClientProt.kt": "// 1 entries\n    OP_0(0, 1),\n",
                             KOTLIN + "AndroidZone.kt": f"object AndroidZoneProts {{\n    const val ZONE_{name}: Int = 0\n    const val LOC_MERGE: Int = 1\n    is X -> {{ buf.p1(ZONE_{name}); }}\n}}\n"}
        for repo, old, new in (("client", client("throws"), client("runs")), ("fork", toml("1"), toml("2"))):
            before = self.commit(repo, old)
            live = self.commit(repo, new)
            self.git(repo, "update-ref", "refs/remotes/fork/staging", live)
            self.git(repo, "reset", "-q", "--hard", before)
        for version, name in (("1", "OLD"), ("2", "NEW")):
            self.commit("rsprot", prot(name))
            self.git("rsprot", "tag", "android-" + version)
        (self.d / "probe.tsv").write_text("interface\tmethod\tresult\nnet.runelite.api.Client\ta()\tpass\n")
        env = {**os.environ, "HD_LIVE": self.git("client", "rev-parse", "refs/remotes/fork/staging"), "HD_ROOT": str(self.d), "HD_STATE": str(self.d / "state"),
               "API_PROBE": str(self.d / "probe.tsv"), "FORK_REPO": str(self.d / "fork"), "RSPROT": str(self.d / "rsprot")}
        r = subprocess.run([sys.executable, PROGRESS, ".", "--units"], cwd=self.d / "client", env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual({u["id"]: u["measured"] for u in map(json.loads, r.stdout.splitlines())},
                         {"api:Client.a()": True, "packet:s2c:NEW": False, "packet:c2s:0": False, "zone:ZONE_NEW": True, "zone:LOC_MERGE": False, "plugin:Agility": True})


if __name__ == "__main__":
    unittest.main()
