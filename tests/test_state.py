"""No test writes in a harness's own state/, or waits in the machine's queue (tests/__init__.py)."""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import tests

ROOT = Path(__file__).resolve().parents[1]
SAYS = f"""import sys; sys.path[:0] = [{str(ROOT / "stack")!r}, {str(ROOT / "harness")!r}]
import json, hook, mobile, room, server, store
print(json.dumps([store.STATE, hook.STACKS, server.STATE, server.scripts("live"), mobile.ONE_PHONE, mobile.BUILD, room.slots()]))"""


def places(env) -> list:
    """Where the harness's programs write, as a process with that environment and nothing patched has it."""
    env = {k: v for k, v in env.items() if k != "CLIENT_BUILD"}
    return json.loads(subprocess.run([sys.executable, "-c", SAYS], env=env, capture_output=True, text=True, check=True).stdout)


class State(unittest.TestCase):
    def test_a_test_and_what_it_starts_write_in_a_folder_of_their_own(self):
        own, slots = os.environ["HD_STATE"], os.environ["HD_SLOTS"]
        self.assertEqual([tests.OWN] * 2, [os.path.dirname(own), os.path.dirname(slots)])
        self.assertEqual(tempfile.gettempdir(), os.path.dirname(tests.OWN))
        self.assertEqual([own, f"{own}/stack", f"{own}/stack", f"{own}/clientscripts/live", f"{own}/emulator-port.lock", f"{own}/client", slots], places(os.environ))

    def test_outside_the_tests_it_is_the_harness_s_own(self):
        own, home = f"{ROOT}/state", os.path.expanduser("~/RuneHarness/state")
        self.assertEqual([own, f"{own}/stack", f"{own}/stack", f"{own}/clientscripts/live", f"{home}/emulator-port.lock", f"{own}/client", os.path.expanduser("~/.cache/hd")],
                         places({k: v for k, v in os.environ.items() if k not in ("HD_STATE", "HD_SLOTS")}))

    def test_no_program_names_the_folder_itself(self):
        """store.STATE and room.slots are what the tests turn away: a path made beside them would lead back to the real one."""
        found = [f"{f.name}: {line.strip()}" for d in ("harness", "stack") for f in sorted((ROOT / d).glob("*.py")) for line in f.read_text().splitlines()
                 if re.search(r"""(join\(.*|/ *)["']state["']|["'][^"' ]*/state(/[^"']*)?["']""", line) and "HD_STATE" not in line
                 or re.search(r"\.cache/hd\b", line) and "HD_SLOTS" not in line]
        self.assertEqual([], found)
