"""The two sessions' start scripts, run with a stand-in for claude, which says what it sees of a throwaway private folder."""
import os, shutil, subprocess, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLAUDE = """#!/bin/bash
printf '%s\\n' "$* sees:$(ls private)" >>said
[ "$(wc -l <said)" = 1 ] || exit 0
sed 's/ "begin"/ "begin again"/' harness/orchestrator.sh >new && chmod +x new && mv new harness/orchestrator.sh
mkdir -p state && touch state/restart
"""


class Sessions(unittest.TestCase):
    def run_script(self, name: str) -> list[str]:
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        os.makedirs(f"{d}/harness"), os.makedirs(f"{d}/bin"), os.makedirs(f"{d}/private/theirs")
        for f in ("orchestrator.sh", "driver.sh", "apart.py"):
            shutil.copy(f"{ROOT}/harness/{f}", f"{d}/harness/{f}")
        with open(f"{d}/bin/claude", "w") as f:
            f.write(CLAUDE)
        os.chmod(f"{d}/bin/claude", 0o755)
        subprocess.run([f"{d}/harness/{name}"], check=True, timeout=30, env={**os.environ, "TMUX": "x", "HD_PRIVATE": f"{d}/private", "PATH": f"{d}/bin:{os.environ['PATH']}"})
        with open(f"{d}/said") as f:
            return f.read().splitlines()

    def test_the_orchestrator_starts_with_remote_control_and_its_successor_from_the_script_as_it_is_then(self):
        first, second = self.run_script("orchestrator.sh")
        self.assertIn("--agent orchestrator --remote-control Orchestrator begin sees:", first)
        self.assertTrue(first.endswith("sees:"), first)
        self.assertTrue(second.endswith("--remote-control Orchestrator begin again sees:"), second)

    def test_the_driver_starts_with_remote_control(self):
        self.assertTrue(self.run_script("driver.sh")[0].endswith("--agent driver --settings .claude/roles/driver.json --remote-control Driver sees:"))
