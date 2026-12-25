"""The track scripts' shell: no check pipes a command into a grep that exits early (-q, -m, -l, -L). Under pipefail the writer's
SIGPIPE then fails a check that matched (fault 695); grep PATTERN >/dev/null reads to the end. Every track's gate records
its result under the pass's key (HD_KEY)."""
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PIPED = re.compile(r"(?<!\|)\|&?(?!\|)(?:\s|\\\n)*(?:LC_ALL=\S+\s+)?[efz]?grep((?:\s+-\S+)+)")
EARLY = re.compile(r"\s(-[A-Za-z]*[qmlL]|--(quiet|silent|max-count|files-with))")


def early(text):
    return [m[0].strip() for m in PIPED.finditer(re.sub(r"(?m)^\s*#.*$", "", text)) if EARLY.search(m[1])]


class EarlyGrep(unittest.TestCase):
    def test_no_track_script_pipes_into_an_early_exiting_grep(self):
        self.assertEqual([len(early(t)) for t in ("a | grep -q x", "a |\n  grep -F -m1 x", "a | grep x >/dev/null", "a || grep -q x f", "grep -q x f")], [1, 1, 0, 0, 0])
        scripts = {}
        for f in (ROOT / "tracks").rglob("*"):
            if f.is_file() and re.match(rb"#!.*\b(ba)?sh\b", (b := f.read_bytes())): scripts[str(f.relative_to(ROOT))] = b.decode()
        self.assertIn("tracks/client/track.sh", scripts)
        self.assertEqual({f: e for f, t in scripts.items() if (e := early(t))}, {})


BUILD = """#!/usr/bin/env bash
set -euo pipefail
verb=$1; slug=$2; arg=${3:-}; self=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd); hd="python3 $HD_ROOT/harness/hd.py"
repo=$HD_REPO; state=$HD_ROOT/state/$slug; ev=$state; copy=$repo; mkdir -p "$state"
tree() { tc=$TCOMMIT; }
cause() { tail -1 "$1"; }
build() { echo "the cause" > "$state/build-$T-1.log"; [ -z "$HD_KEY" ] || $hd job build "$HD_KEY" fail; exit "$BUILD_EXIT"; }
if [ "${BASH_SOURCE[0]}" = "$0" ]; then "$verb"; fi
"""   # the client's and the fork's build.sh: what gate.sh sources of it, and a build that exits as told


class GateKey(unittest.TestCase):  # h-client-gate-key-drops-head-suffix: a result under another key is one the pass never reads, so it starts the gate again
    def gate(self, track, key, build_exit=0):
        """`track.sh gate` as the pass starts it, hd a recorder: its exit and the results recorded (the kind of call, the key)."""
        with tempfile.TemporaryDirectory() as d:
            root, repo = Path(d) / "root", Path(d) / "repo"
            (root / "harness/changes").mkdir(parents=True); (root / "harness/changes/x.md").write_text("")
            (root / "harness/hd.py").write_text(f"import json, sys\nif sys.argv[1] in ('gate', 'job'): open({d + '/calls'!r}, 'a').write(json.dumps(sys.argv[1:]) + '\\n')\n")
            shutil.copytree(ROOT / "tracks", root / "tracks")
            if track in ("client", "fork"):
                (root / "tracks" / track / "build/build.sh").write_text(BUILD)
            git = lambda *a: subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True, text=True).stdout.strip()
            repo.mkdir(); git("init", "-q"); (repo / "f").write_text("f"); git("add", "f"); git("commit", "-qm", "f")
            tc = git("rev-parse", "HEAD")
            env = {"PATH": os.environ["PATH"], "HOME": d, "HD_ROOT": str(root), "HD_REPO": str(repo), "HD_SLUG": "x", "HD_KEY": key, "HD_TREE": "t1", "HD_TCOMMIT": tc,
                   "T": "t1", "TCOMMIT": tc, "HEAD": tc, "BUILD_EXIT": str(build_exit)}
            r = subprocess.run([str(root / "tracks" / track / "track.sh"), "gate", "x", key or tc], env=env, capture_output=True, text=True)
            calls = Path(d) / "calls"
            return r.returncode, [json.loads(c)[:4] for c in calls.read_text().splitlines()] if calls.exists() else [], r.stderr

    def test_every_track_records_its_gate_under_the_pass_key(self):
        for track in sorted(p.parent.name for p in (ROOT / "tracks").glob("*/track.sh")):
            with self.subTest(track):
                rc, calls, err = self.gate(track, "t1_h9a265af56c05:r-1")
                self.assertEqual((rc, [c[:3] for c in calls]), (0, [["gate", "x", "t1_h9a265af56c05:r-1"]]), err)

    def test_a_failed_build_is_the_gates_failure_under_the_pass_key(self):
        for track in ("client", "fork"):
            with self.subTest(track):
                rc, calls, err = self.gate(track, "t1_h9a265af56c05:r-1", build_exit=1)
                self.assertEqual((rc, calls), (1, [["job", "gate", "t1_h9a265af56c05:r-1", "fail"]]), err)
        self.assertEqual(self.gate("fork", "t1_h9a265af56c05:r-1", build_exit=75)[:2], (75, []))   # the host's fault: no result, the pass starts it again

    def test_a_ships_gate_has_no_job_key(self):
        self.assertEqual(self.gate("client", "")[1][0][:3], ["gate", "x", "t1:client-1"])
        self.assertEqual(self.gate("client", "", build_exit=1)[1], [["job", "gate", "t1:client-1", "fail"]])


if __name__ == "__main__":
    unittest.main()
