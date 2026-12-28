"""The two sessions' start scripts, run with a stand-in for claude."""
import os, shutil, subprocess, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLAUDE = """#!/bin/bash
printf '%s\\n' "$*" >>said
[ "$(wc -l <said)" = 1 ] || exit 0
sed 's/ "begin"/ "begin again"/' harness/orchestrator.sh >new && chmod +x new && mv new harness/orchestrator.sh
mkdir -p state && touch state/restart
"""


class Sessions(unittest.TestCase):
    def run_script(self, name: str) -> list[str]:
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        os.makedirs(f"{d}/harness"), os.makedirs(f"{d}/bin")
        for f in ("orchestrator.sh", "driver.sh"):
            shutil.copy(f"{ROOT}/harness/{f}", f"{d}/harness/{f}")
        with open(f"{d}/bin/claude", "w") as f:
            f.write(CLAUDE)
        os.chmod(f"{d}/bin/claude", 0o755)
        subprocess.run([f"{d}/harness/{name}"], check=True, timeout=30, env={**os.environ, "TMUX": "x", "PATH": f"{d}/bin:{os.environ['PATH']}"})
        with open(f"{d}/said") as f:
            return f.read().splitlines()

    def test_the_orchestrator_starts_with_remote_control_and_its_successor_from_the_script_as_it_is_then(self):
        first, second = self.run_script("orchestrator.sh")
        self.assertIn("--agent orchestrator --remote-control Orchestrator begin", first)
        self.assertTrue(second.endswith("--remote-control Orchestrator begin again"), second)

    def test_the_driver_starts_with_remote_control(self):
        self.assertIn("--agent driver --settings .claude/roles/driver.json --remote-control Driver", self.run_script("driver.sh")[0])
