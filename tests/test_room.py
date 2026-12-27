"""Builds never overlap past their slots, leave nothing running, and end when the machine stalls (REQUIREMENTS H7)."""
import contextlib
import io
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from types import SimpleNamespace
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "harness"), os.path.join(ROOT, "stack")]
import land  # noqa: E402
import room  # noqa: E402
import store  # noqa: E402
import sweep  # noqa: E402

CFG = SimpleNamespace(builds=1)
CALM, STALL, OVER = ((f"some avg10=99.00 avg60=99.00 avg300=9.00 total=1\nfull avg10={a} avg60={b} avg300=9.00 total=1\n") for a, b in (("12.00", "3.00"), ("97.10", "95.33"), ("0.00", "80.00")))


class Room(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.pressure = os.path.join(d.name, "pressure")
        self.says(CALM)
        for p in (mock.patch.dict(os.environ, HD_SLOTS=d.name), mock.patch.object(room, "PRESSURE", self.pressure), mock.patch.object(room, "UNIT", f"hd-test{os.getpid()}")):
            p.start()
            self.addCleanup(p.stop)

    def says(self, text):
        with open(self.pressure, "w") as f:
            f.write(text)

    def until(self, true):
        end = time.time() + 15
        while not true():
            self.assertLess(time.time(), end)
            time.sleep(0.1)

    def test_a_second_build_waits_for_the_first(self):
        inside = threading.Event()

        def second():
            with room.build(CFG):
                inside.set()
        with room.build(CFG):
            t = threading.Thread(target=second)
            t.start()
            self.assertFalse(inside.wait(1.3))
        t.join(10)
        self.assertTrue(inside.is_set())

    def test_a_build_takes_its_daemons_with_it_and_has_no_limit(self):
        with room.build(CFG) as scope:
            pid = int(land.run("setsid sleep 300 >/dev/null 2>&1 & echo $!; cat /sys/fs/cgroup$(cut -d: -f3 /proc/self/cgroup)/memory.max >&2", "/tmp", scope).split()[0])
            self.assertEqual(1, len(room.scopes()))
        self.until(lambda: not room.scopes())
        self.assertFalse(any(x == str(pid) for x in subprocess.run(["pgrep", "-x", "sleep"], capture_output=True, text=True).stdout.split()))

    def test_the_build_of_a_killed_process_ends_before_the_next_starts(self):
        script = (f"import sys, subprocess; sys.path.insert(0, {os.path.join(ROOT, 'harness')!r}); import room; from types import SimpleNamespace as N; room.UNIT = {room.UNIT!r}\n"
                  "with room.build(N(builds=1)) as s: subprocess.run([*s, 'sleep', '300'])")
        owner = subprocess.Popen([sys.executable, "-c", script])
        self.until(room.scopes)
        self.assertEqual([], room.sweep())   # its owner lives
        owner.send_signal(signal.SIGKILL)
        owner.wait()
        self.assertEqual(1, len(room.scopes()))   # it runs on, and its slot is free
        with room.build(CFG):
            self.until(lambda: not room.scopes())

    def test_a_build_ends_when_the_machine_stalls_and_says_nothing_of_the_change(self):
        for text, stalled in ((CALM, False), (OVER, False), (STALL, True)):   # OVER: the last minute was, this moment is not
            self.says(text)
            self.assertEqual(stalled, room.stalled())
        with contextlib.redirect_stderr(io.StringIO()) as said, self.assertRaises(land.CouldNotRun), room.build(CFG) as scope:
            land.run("sleep 300", "/tmp", scope)
        self.assertIn("the machine stalled", said.getvalue())

    def test_the_kernel_says_whether_the_machine_stalls(self):
        with mock.patch.object(room, "PRESSURE", "/proc/pressure/memory"):
            self.assertIn(room.stalled(), (True, False))


class Orphan(unittest.TestCase):
    def test_a_server_goes_with_its_process_or_its_run(self):
        me = (os.getpid(), store.pid_start(os.getpid()))
        run = lambda change, ended, who=me: {"change": change, "ended_at": ended, "session_pid": who[0], "session_start": who[1]}
        mine = "%d %d" % me
        for name, owner, runs, goes in (
                ("a", "", [run("a", "then")], False),                      # a person's
                ("a", f"{me[0]} 1", [], True),                             # another process has its pid now
                ("a", mine, [], False),                                    # no run's: its session lives
                ("a", mine, [run("a", None)], False),
                ("a", mine, [run("a", "then")], True),
                ("a-two", mine, [run("a", "then")], True),
                ("a", mine, [run("a", "then"), run("a", None)], False),    # its change runs again
                ("ab", mine, [run("a", "then")], False),                   # another change's
                ("a", mine, [run("a", "then", (1, 1))], False)):           # the run was another session's
            with self.subTest(name=name, owner=owner, runs=runs):
                self.assertEqual(goes, bool(sweep.orphan(name, owner, runs)))


if __name__ == "__main__":
    unittest.main()
