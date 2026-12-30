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

CFG = SimpleNamespace(builds=1, free=0)
CALM, STALL, OVER = ((f"some avg10=99.00 avg60=99.00 avg300=9.00 total=1\nfull avg10={a} avg60={b} avg300=9.00 total=1\n") for a, b in (("12.00", "3.00"), ("97.10", "95.33"), ("0.00", "80.00")))


class Room(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.pressure = os.path.join(d.name, "pressure")
        self.says(CALM)
        for p in (mock.patch.dict(os.environ, HD_SLOTS=d.name, GRADLE_USER_HOME=os.path.join(d.name, "gradle")), mock.patch.object(room, "PRESSURE", self.pressure), mock.patch.object(room, "UNIT", f"hd-test{os.getpid()}")):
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

    def test_a_build_that_asks_for_a_client_is_refused_and_the_next_one_starts(self):
        """2026-12-29: a P3 harness check waited in its slot for the phone a replay of hours had, two P1 builds behind it."""
        ask = (f"import sys; sys.path[:0] = {sys.path[:2]!r}; import memory; memory.room.UNIT = {room.UNIT!r}\n"
               "with memory.starting('phone', 'live', 'check-h'): pass")
        began, first = [], threading.Event()

        def build(place, cmd):
            with room.build(CFG) as scope:
                began.append(place)
                env = dict(os.environ)   # the test changes it once `first` is set, and a fork meanwhile fails
                first.set()
                return subprocess.run([*scope, sys.executable, "-c", cmd], env=env, capture_output=True, text=True, timeout=60)
        with room.queued("promise", "1", "check-merge", "", place="P1 1 0 1") as replay:   # it has the phone until this is left
            with open(os.path.join(os.environ["HD_SLOTS"], "queue", replay()), "w") as f:
                f.write("phone 2.9")
            with mock.patch.dict(os.environ, HD_PLACE="P3 1 1 2"):
                harness = []
                t = threading.Thread(target=lambda: harness.append(build("P3 1 1 2", ask)))
                t.start()
                self.assertTrue(first.wait(10))
            with mock.patch.dict(os.environ, HD_PLACE="P1 1 1 3"):
                self.assertEqual(0, build("P1 1 1 3", "").returncode)
            t.join(10)
        self.assertEqual(["P3 1 1 2", "P1 1 1 3"], began)
        self.assertIn("the phone of live as check-h is asked for inside a build", harness[0].stderr)
        self.assertFalse(room.building())

    def test_the_slot_goes_to_the_best_place_and_a_dead_process_has_none(self):
        """The waits of 2026-12-29: three tidy-ups that came later were built before the fix of a P1."""
        built, ts, waits = [], [], lambda: len(room.queue("build"))

        def one(place):
            with room.build(CFG):
                built.append(place)

        def come(place):
            n = waits()
            with mock.patch.dict(os.environ, HD_PLACE=place):
                ts.append(threading.Thread(target=one, args=(place,)))
                ts[-1].start()
                self.until(lambda: waits() == n + 1)
        script = f"import sys; sys.path.insert(0, {os.path.join(ROOT, 'harness')!r}); import room; room.wait('build', lambda: False)"
        with room.build(CFG):
            with subprocess.Popen([sys.executable, "-c", script], env={**os.environ, "HD_PLACE": "P0 0 0 1"}) as p:
                self.until(lambda: waits() == 1)
                for place in ("P3 1 1 10", "P1 1 1 13", "P1 1 1 12", "P1 1 0 14", "P1 0 1 15"):
                    come(place)
                self.assertTrue(room.queue("build")[0].startswith("build P0 0 0 1 "))
                p.kill()
        for t in ts:
            t.join(30)
        self.assertEqual(["P1 0 1 15", "P1 1 0 14", "P1 1 1 12", "P1 1 1 13", "P3 1 1 10"], built)

    def test_what_holds_a_lock_stands_where_the_best_that_waits_for_it_does(self):
        """A P3 landing whose build let every P2 check go first held up the P1 landing behind it."""
        with mock.patch.object(land, "STATE", os.environ["HD_SLOTS"]), mock.patch.dict(os.environ, HD_PLACE="P3 0 1 10", HD_HOLDS=""), land.only_one("land.fork"):
            with room.queued("build") as mine, room.queued("build", place="P2 1 1 11") as check:
                check = check()
                self.assertEqual([check, mine()], room.queue("build"))
                with room.queued("land.fork", place="P1 0 1 12"):
                    self.assertTrue(mine().startswith("build P1 0 1 12 "))
                    self.assertEqual([mine(), check], room.queue("build"))
                mine()   # as each look does
                self.assertEqual([check, mine()], room.queue("build"))

    def test_a_build_takes_its_daemons_with_it_and_has_no_limit(self):
        with room.build(CFG) as scope:
            pid = int(land.run("setsid sleep 300 >/dev/null 2>&1 & echo $!; cat /sys/fs/cgroup$(cut -d: -f3 /proc/self/cgroup)/memory.max >&2", "/tmp", scope).split()[0])
            self.assertEqual(1, len(room.scopes()))
        self.until(lambda: not room.scopes())
        self.assertFalse(any(x == str(pid) for x in subprocess.run(["pgrep", "-x", "sleep"], capture_output=True, text=True).stdout.split()))

    def test_the_build_of_a_killed_process_ends_before_the_next_starts(self):
        script = (f"import sys, subprocess; sys.path.insert(0, {os.path.join(ROOT, 'harness')!r}); import room; from types import SimpleNamespace as N; room.UNIT = {room.UNIT!r}\n"
                  "with room.build(N(builds=1, free=0)) as s: subprocess.run([*s, 'sleep', '300'])")
        owner = subprocess.Popen([sys.executable, "-c", script])
        self.until(room.scopes)
        self.assertEqual([], room.sweep())   # its owner lives
        owner.send_signal(signal.SIGKILL)
        owner.wait()
        self.assertEqual(1, len(room.scopes()))   # it runs on, and its slot is free
        with room.build(CFG):
            self.until(lambda: not room.scopes())

    def test_a_build_never_finds_the_kotlin_daemon_of_a_killed_one(self):   # its file names a port nothing listens on: a connect there hung 19 minutes
        daemon = "d=${GRADLE_OPTS##*-Dkotlin.daemon.options=runFilesPath=}; echo $d; ls -A $d; : > $d/kotlin-daemon.2026-12-28T08-08-28.699Z.99d7.17096.run"
        seen = []
        with mock.patch.dict(os.environ, GRADLE_OPTS="-Dkept=1"):
            for _ in range(2):
                with room.build(CFG) as scope:
                    seen += land.run(daemon, "/tmp", scope).split("\n")[:-1]
                    self.assertTrue(any(x.startswith("GRADLE_OPTS=-Dkept=1 ") for x in scope), scope)
                    self.assertTrue(os.listdir(seen[-1]))
                self.assertFalse(os.path.exists(seen[-1]))
        self.assertEqual(2, len(set(seen)), seen)   # a folder each, and nothing in either
        script = (f"import sys, os, signal; sys.path[:0] = [{os.path.join(ROOT, 'harness')!r}]; import land, room; from types import SimpleNamespace as N; room.UNIT = {room.UNIT!r}\n"
                  f"with room.build(N(builds=1, free=0)) as s: land.run({daemon!r}, '/tmp', s); os.kill(os.getpid(), signal.SIGKILL)")
        subprocess.run([sys.executable, "-c", script], stderr=subprocess.DEVNULL)
        left = lambda: [x for x in os.listdir(os.environ["HD_SLOTS"]) if x.endswith(".kotlin")]
        self.assertEqual(1, len(left()))
        with room.build(CFG) as scope:
            mine = land.run(daemon, "/tmp", scope).split()
            self.assertEqual([os.path.basename(x) for x in mine], left())   # the killed owner's went before this one's began

    def test_what_no_build_read_for_two_days_leaves_gradles_cache_when_none_runs(self):   # 2026-12-30: 116 GB of it, C: 7 GB from where no build starts
        d, day = os.path.join(os.environ["GRADLE_USER_HOME"], "caches/build-cache-1"), 86400
        os.makedirs(d)
        old, late, used, new = (x * 32 for x in "abcd")
        part, lock, marks = "e" * 32 + "-1.part", "build-cache-1.lock", "gc.properties"
        for name, read, written in ((old, 4, 4), (part, 4, 4), (late, 2.5, 9), (used, 0, 9), (new, 0, 0), (lock, 9, 9), (marks, 9, 9)):
            with open(os.path.join(d, name), "w"):
                pass
            os.utime(os.path.join(d, name), (time.time() - read * day, time.time() - written * day))
        two, every = SimpleNamespace(builds=2, free=0), set(os.listdir(d))
        with open(os.path.join(os.environ["HD_SLOTS"], "build.2.lock"), "a") as other:
            self.assertTrue(room.taken(other))   # a build in the other slot may be about to open any of them
            with room.build(two):
                self.assertEqual(every, set(os.listdir(d)))
        with room.build(two):
            self.assertEqual(every - {old, part}, set(os.listdir(d)))
            with room.build(two):   # the slot it looked at is free again
                pass
        os.utime(os.path.join(d, late), (0, 0))
        with mock.patch.object(room, "low", return_value="full"), self.assertRaises(room.CouldNotRun), room.build(CFG):
            pass
        self.assertNotIn(late, os.listdir(d))   # a full disk is when it matters: a compaction gives back what is gone by then

    def test_a_build_ends_when_the_machine_stalls_and_says_nothing_of_the_change(self):
        for text, stalled in ((CALM, False), (OVER, False), (STALL, True)):   # OVER: the last minute was, this moment is not
            self.says(text)
            self.assertEqual(stalled, room.stalled())
        with contextlib.redirect_stderr(io.StringIO()) as said, self.assertRaises(land.CouldNotRun), room.build(CFG) as scope:
            land.run("sleep 300", "/tmp", scope)
        self.assertIn("the machine stalled", said.getvalue())

    def test_no_build_starts_while_the_disk_under_the_virtual_ones_is_low(self):   # C: was full while WSL's own disk said 805 GB
        disk, starts = "/mnt/c", []
        for free, mounted, says in ((100, True, ""), (99, True, "99 GB free on /mnt/c, below 100"), (500, False, "/mnt/c, the disk that holds the builds, is not mounted")):
            at = lambda path: SimpleNamespace(f_bavail=(free if path == disk else 805) * 10**6, f_frsize=1000)
            for builds in (0, 1):
                cfg = SimpleNamespace(builds=builds, free=100, disk=disk)
                with self.subTest(free=free, builds=builds), mock.patch.object(room.os, "statvfs", at), mock.patch.object(room.os.path, "ismount", lambda p: mounted):
                    self.assertTrue(room.low(cfg).startswith(says) and bool(room.low(cfg)) == bool(says), room.low(cfg))
                    with contextlib.suppress(land.CouldNotRun), room.build(cfg):
                        starts.append(free)
        self.assertEqual([100, 100], starts)

    def test_a_virtual_disk_is_said_by_its_size_and_what_is_free_inside(self):
        with tempfile.TemporaryDirectory() as d:
            with open(f"{d}/a.vhdx", "w") as f:
                f.truncate(9 * 10**9)   # sparse: it takes no room
            df = "printf 'Filesystem 1-blocks Used Available\\noverlay 99 %s 9\\n' 7000000000"
            self.assertEqual("a.vhdx 9 GB, 2 GB free inside; b.vhdx not read; a.vhdx not read",
                             room.held(SimpleNamespace(disk=d, holds={"a.vhdx": df, "b.vhdx": df, "./a.vhdx": "exit 1"})))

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

    def test_a_phone_goes_with_its_process_or_its_run_on_a_server_that_stays(self):   # left up, it would hold off every other start
        me = (os.getpid(), store.pid_start(os.getpid()))
        runs = [{"change": c, "ended_at": e, "session_pid": me[0], "session_start": me[1]} for c, e in (("a", "then"), ("b", None))]
        with tempfile.TemporaryDirectory() as t, mock.patch.object(sweep.server, "STATE", t):
            for d, owner in {"live/mobile-a": "%d %d" % me, "live/mobile-b": "%d %d" % me, "live/mobile-check-c": f"{me[0]} 1", "live/mobile-me": "", "a/mobile": "%d %d" % me}.items():
                os.makedirs(f"{t}/{d}")
                with open(f"{t}/{d}/owner", "w") as f:
                    f.write(owner)
            os.makedirs(f"{t}/live/mobile-stopped")
            for d, launcher in {"b": "%d %d" % me, "killed": f"{me[0]} 1"}.items():
                os.makedirs(f"{t}/live/mobile-{d}", exist_ok=True)
                for name, text in ("owner", "%d %d" % me), ("launcher", launcher):
                    with open(f"{t}/live/mobile-{d}/{name}", "w") as f:
                        f.write(text)
            self.assertEqual({("live", "a"), ("live", "check-c"), ("live", "killed"), ("a", "")}, set(sweep.phones(runs)))


if __name__ == "__main__":
    unittest.main()
