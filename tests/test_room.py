"""A build or a test server starts only while the memory it needs is available (REQUIREMENTS H7)."""
import contextlib
import io
import os
import sys
import tempfile
import threading
import unittest
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "harness"))
import land  # noqa: E402
import room  # noqa: E402

AVAILABLE = room.available   # the cases below stand in for it
CFG = SimpleNamespace(builds=1, memory=8)


class Room(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.gb = 0
        for p in (mock.patch.dict(os.environ, HD_SLOTS=d.name), mock.patch.object(room, "available", lambda: self.gb)):
            p.start()
            self.addCleanup(p.stop)

    def start(self, kind):
        """A start in a thread: (it is in, let it end)."""
        inside, end = threading.Event(), threading.Event()

        def run():
            with kind(CFG):
                inside.set()
                end.wait()
        t = threading.Thread(target=run, daemon=True)
        t.start()
        self.addCleanup(t.join)
        self.addCleanup(end.set)
        return inside, end

    def test_each_waits_for_its_own_need(self):
        for kind, need in ((room.build, 8), (room.server, 4)):
            with self.subTest(kind.__name__), contextlib.redirect_stderr(io.StringIO()) as said:
                self.gb = need - 0.1
                inside, end = self.start(kind)
                self.assertFalse(inside.wait(1.3))
                self.assertIn(f"waits for {need} GB", said.getvalue())
                self.gb = need
                self.assertTrue(inside.wait(5))
                end.set()

    def test_a_server_leaves_a_running_build_its_memory(self):
        self.gb = 11
        building, built = self.start(room.build)
        self.assertTrue(building.wait(5))
        with contextlib.redirect_stderr(io.StringIO()):
            inside, _ = self.start(room.server)
            self.assertFalse(inside.wait(1.3))
            built.set()
            self.assertTrue(inside.wait(5))

    def test_a_build_short_of_memory_holds_no_slot(self):
        self.gb = 5
        with contextlib.redirect_stderr(io.StringIO()):
            waiting, _ = self.start(room.build)
            self.assertFalse(waiting.wait(1.3))
            self.assertEqual(0, room.building())
            inside, end = self.start(room.server)   # what fits goes on
            self.assertTrue(inside.wait(5))
            end.set()
            self.gb = 8
            self.assertTrue(waiting.wait(5))

    def test_a_build_past_its_memory_is_killed_whole_and_says_nothing_of_the_change(self):
        self.gb = 8
        with room.build(CFG) as scope:
            self.assertIn(f"MemoryMax={room.BUILD * 2**30}", scope)
        greedy = "%s -c 'b = [bytearray(2**20) for i in range(300)]'; echo FAIL test/x it was killed; exit 1" % sys.executable
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(land.CouldNotRun):
            land.run(greedy, "/tmp", room.capped(0.1, f"hd-test-{os.getpid()}-a"))
        self.assertEqual("ok\n", land.run("echo ok", "/tmp", room.capped(0.1, f"hd-test-{os.getpid()}-b")))

    def test_a_build_stalled_at_its_limit_is_killed_and_one_that_gets_on_is_not(self):
        for full, killed in (("12.00", ""), ("95.33", "1")):
            with self.subTest(full), tempfile.TemporaryDirectory() as d, contextlib.redirect_stderr(io.StringIO()):
                for name, text in (("memory.pressure", f"some avg10=99.00 avg60=99.00 avg300=9.00 total=1\nfull avg10=99.00 avg60={full} avg300=9.00 total=1\n"), ("cgroup.kill", "")):
                    with open(os.path.join(d, name), "w") as f:
                        f.write(text)
                over = threading.Event()
                t = threading.Thread(target=room.ends_stalled, args=(d, over))
                t.start()
                t.join(3)
                over.set()
                t.join()
                with open(os.path.join(d, "cgroup.kill")) as f:
                    self.assertEqual(killed, f.read())

    def test_the_build_is_in_the_scope_that_is_watched(self):
        self.gb = 8
        with room.build(CFG) as scope:
            unit = next(x.split("=")[1] for x in scope if x.startswith("--unit="))
            at = land.run("cat /proc/self/cgroup", "/tmp", scope).strip()
        self.assertTrue(at.endswith(f"/user@{os.getuid()}.service/app.slice/{unit}.scope"), at)

    def test_the_machine_says_what_is_available(self):
        with open("/proc/meminfo") as f:
            total = int(f.readline().split()[1]) / 2**20
        self.assertTrue(0 < AVAILABLE() <= total)


if __name__ == "__main__":
    unittest.main()
