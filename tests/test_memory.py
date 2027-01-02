"""A client starts once Windows has the memory for it, the best place first (REQUIREMENTS H7)."""
import contextlib
import io
import os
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
import desktop  # noqa: E402
import memory  # noqa: E402
import mobile  # noqa: E402
import replay  # noqa: E402
import store  # noqa: E402


FREE = memory.free


class Memory(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.d, self.has, self.there, self.builds, self.began, self.failed, self.going, self.promises = d.name, 0.7, [], [], [], {}, {}, {}
        self.said, self.phone, self.threads, self.servers, self.files, self.asked = io.StringIO(), (), [], set(), 0.0, []
        real = time.sleep
        for p in (mock.patch.dict(os.environ, HD_SLOTS=d.name), mock.patch.multiple(memory, free=lambda: self.has, up=lambda: self.there),
                  mock.patch.object(memory.server, "labels", lambda name: {"hd.owner": "1 1"} if name in self.servers else {}), mock.patch.multiple(memory.wsl, cache=lambda: self.files, back=self.back),
                  mock.patch.object(memory.time, "sleep", lambda s: real(.02)), mock.patch.multiple(memory.room, scopes=lambda: self.builds, building=lambda: False),
                  mock.patch.object(memory.facts, "checks", lambda c: {f"check-{c}"}), mock.patch.object(mobile, "up", lambda: self.phone),
                  mock.patch.multiple(desktop, every=lambda: [(str(n), name, who, "", "") for n, (kind, name, who) in enumerate(self.there) if kind == "desktop"], marked=lambda n: ["1"]),
                  contextlib.redirect_stderr(self.said)):
            p.__enter__()
            self.addCleanup(p.__exit__, None, None, None)
        self.addCleanup(self.over)
        self.real = real

    def over(self):
        """Each thread ends while what it asks is still the test's own: nothing is left that one could wait for."""
        self.has, self.there, self.phone = 99, [], ()
        for _, ends in self.going.values():
            ends.set()
        self.joined(*self.threads)

    def back(self, gb, free):
        """A WSL that holds `files` GB it gives for the asking, all but 2."""
        self.asked.append(round(gb, 1))
        gave = min(gb, max(self.files - 2, 0))
        self.files -= gave
        self.has += gave
        return gave

    def thread(self, does):
        t = threading.Thread(target=does, daemon=True)   # one that never ends fails its test, and does not hold the process
        self.threads.append(t)
        return t

    def joined(self, *threads, seconds=10):
        end = time.monotonic() + seconds
        for t in threads:
            if t.ident:
                t.join(max(0, end - time.monotonic()))
        self.assertEqual([], [t.name for t in threads if t.is_alive()], f"a thread outlives its join: {self.said.getvalue()}")

    def start(self, name, kind="desktop", who="", tier="P2", landing=False, promise=False, plays=1, **more):
        """One that starts in a thread, in the queue when this returns; it is logged in once its event is set. promise: a replay's, which then starts no client."""
        ends = threading.Event()

        def run():
            try:
                with (memory.promised if promise else memory.starting)(kind, name, who, plays=plays, **more) as got:
                    self.promises[name] = got
                    self.began.append(name)
                    ends.wait(20)
            except memory.Failed as e:
                self.failed[name] = str(e)
        t = self.thread(run)
        self.going[name] = t, ends
        with mock.patch.dict(os.environ, HD_PLACE=f"{tier} {int(not landing)} 1 {time.time_ns()}"):
            t.start()
            self.until(lambda: name in self.began or name in self.failed or name in self.names())

    def names(self):
        """The servers of what waits, the first to go first."""
        return [memory.of(f)[1] for f in memory.room.queue("memory")]

    def until(self, true):
        end = time.monotonic() + 10
        while not true():
            self.assertLess(time.monotonic(), end, (self.began, self.failed, self.said.getvalue()))
            self.real(.01)

    def ends(self, name):
        t, ends = self.going[name]
        ends.set()
        self.joined(t)

    def test_a_thread_that_outlives_its_join_fails_the_test_that_started_it(self):
        ends = threading.Event()
        t = self.thread(ends.wait)
        t.start()
        self.assertRaisesRegex(AssertionError, "a thread outlives its join", self.joined, t, seconds=.05)
        ends.set()

    def test_a_start_waits_for_what_its_kind_takes_and_one_gb_more(self):
        for kind, short, enough in (("desktop", 2.9, 3.0), ("phone", 3.8, 3.9)):
            with self.subTest(kind=kind):
                self.has = short
                self.start(kind, kind)
                self.until(lambda: f"the {kind} of {kind} waits for Windows to have {enough:.1f} GB free that nothing was promised: it has {short:.1f}\n" in self.said.getvalue())
                self.real(.2)
                self.assertNotIn(kind, self.began)
                self.has = enough
                self.until(lambda: kind in self.began)
                self.ends(kind)
        self.assertEqual(2, self.said.getvalue().count("waits for"))   # once each, however long
        self.assertEqual([], self.names())

    def test_what_one_that_starts_has_yet_to_take_is_not_the_next_ones(self):   # two at once each saw the same free memory
        self.has = 4.9
        self.start("a")
        self.until(lambda: self.began == ["a"])
        self.start("b")
        self.until(lambda: "the desktop of b waits for Windows to have 3.0 GB free that nothing was promised" in self.said.getvalue())
        self.real(.2)
        self.assertEqual(["a"], self.began)
        self.has = 5.0   # enough for both: neither waits for the other's login
        self.until(lambda: self.began == ["a", "b"])

    def test_the_best_place_goes_first(self):
        for name, how in {"check-3": {"tier": "P3"}, "check-2": {}, "check-2-later": {}, "land-2": {"landing": True}, "check-1": {"tier": "P1"}}.items():
            self.start(name, **how)
        order = ["check-1", "land-2", "check-2", "check-2-later", "check-3"]
        self.assertEqual(order, self.names())
        self.has = 3
        for n, name in enumerate(order, 1):
            self.until(lambda: len(self.began) == n)
            self.real(.1)
            self.assertEqual(order[:n], self.began)
            self.ends(name)

    def test_a_replays_promise_holds_against_a_better_one_until_its_client_has_its_memory(self):
        self.has = 3.0
        self.start("check-a", tier="P3", promise=True)
        self.until(lambda: self.began == ["check-a"])
        self.start("b", tier="P1")
        self.real(.2)
        self.assertNotIn("b", self.began)
        self.has = 2.5   # what is not the harness's took some
        with mock.patch.dict(os.environ, HD_PROMISE=self.promises["check-a"], HD_PLACE="P3 1 1 1"):
            client = self.thread(lambda: memory.starting("desktop", "check-a").__enter__() or self.began.append("its client"))
            client.start()
            self.until(lambda: self.names() == ["b", "check-a"])
        self.real(.2)
        self.assertEqual(["check-a"], self.began)
        self.has = 3.0
        self.until(lambda: self.began == ["check-a", "its client"])   # though b's place is better: a server is up for it
        self.joined(client)
        self.real(.2)
        self.assertNotIn("b", self.began)   # it has not logged in
        memory.owe(self.promises["check-a"])
        self.until(lambda: "b" in self.began)

    def test_one_that_waits_for_the_phone_holds_off_no_desktop(self):
        self.has, self.phone = 50, ("live", "x")
        self.start("check-b", "phone", tier="P1")
        self.until(lambda: "the phone of check-b waits for the phone of live as x to end\n" in self.said.getvalue())
        self.start("c", tier="P3")
        self.until(lambda: self.began == ["c"])
        self.phone = ()
        self.until(lambda: self.began == ["c", "check-b"])
        self.start("d", "phone")
        self.until(lambda: "the phone of d waits for the phone of check-b to end" in self.said.getvalue())   # promised, not up yet

    def test_the_phone_goes_to_the_fewest_scenarios_and_what_waits_for_it_stands_as_its_best(self):
        self.has, self.phone = 50, ("check-a", "")
        self.start("check-hours", "phone", tier="P1", promise=True, plays=200)
        self.start("check-few", "phone", tier="P3", plays=3)
        self.start("check-few-later", "phone", tier="P3", plays=3)
        self.has = 1.0
        self.assertEqual("check-few", self.shorter("check-a", 4, "phone"))
        self.assertEqual("", self.shorter("check-a", 3, "phone"))   # as few: it would only pass to and fro
        self.assertEqual("", self.shorter("check-check-few", 4, "phone"))   # its own run's stays until this is over, and would be the one to start
        self.has, self.phone = 0, ()
        self.start("d", tier="P2")
        self.has = 4.0   # for one of them
        self.until(lambda: self.began)
        self.real(.2)
        self.assertEqual(["check-few"], self.began)   # before d too: a P1 waits behind it
        self.has = 50
        self.until(lambda: self.began == ["check-few", "d"])
        self.ends("check-few")
        self.until(lambda: self.began[2:] == ["check-few-later"])
        self.ends("check-few-later")
        self.until(lambda: self.began[3:] == ["check-hours"])

    def shorter(self, name, left, kind="desktop", took=0.0):
        return (f := memory.shorter(name, left, kind, took)) and memory.of(f)[1]

    def test_a_replay_gives_its_memory_only_where_it_is_what_a_shorter_one_waits_for(self):
        self.has = 1.0
        self.assertEqual("", self.shorter("check-a", 9))
        self.start("check-b", plays=3)
        self.assertEqual("check-b", self.shorter("check-a", 4))
        self.assertEqual("", self.shorter("check-a", 3))
        self.assertEqual("", self.shorter("check-b", 9))   # one on its own server
        self.assertEqual("", self.shorter("check-check-b", 9))   # its own run's
        self.has = 0.5
        self.assertEqual("", self.shorter("check-a", 9))   # not enough with its client
        self.assertEqual("check-b", self.shorter("check-a", 9, took=0.5))   # and with what its server took
        other = memory.path(f"promise P2 1 1 1 {os.getpid()} {store.pid_start(os.getpid())} 1 other")
        self.has = 2.5
        with open(other, "w") as f:
            f.write("desktop 2.0")
        self.assertEqual("", self.shorter("check-a", 9))   # what another was promised is not there
        os.remove(other)
        with mock.patch.object(memory, "free", lambda: 3.0):
            self.assertEqual("", self.shorter("check-a", 9))   # it is about to start
        self.start("check-hours", tier="P1", plays=600)
        self.assertEqual("", self.shorter("check-a", 9))   # it would be the one to start
        self.assertEqual("check-hours", self.shorter("check-a", 601))
        self.phone = ("live", "x")
        self.start("check-c", "phone", tier="P0")
        self.assertEqual("check-hours", self.shorter("check-a", 601))   # what waits for a phone that is there waits for no memory
        self.assertEqual([], self.began)

    def test_one_that_gave_way_stands_behind_whom_it_gave_way_to_until_that_one_has_its_memory(self):
        self.start("check-few", tier="P3")
        few, = memory.room.queue("memory")
        self.start("check-mid", tier="P2")
        with memory.room.queued("memory", "-", "2.0", "desktop", "check-a", "", "9", place="P1 0 1 1", behind=few) as mine:
            mine()
            self.assertEqual(["check-mid", "check-few", "check-a"], self.names())
            os.rename(memory.path(few), memory.path(few.replace("memory P3", "memory P0")))   # something better waits for it now
            mine()
            self.assertEqual(["check-few", "check-a", "check-mid"], self.names())
            os.remove(memory.path(few.replace("memory P3", "memory P0")))
            mine()
            self.assertEqual(["check-a", "check-mid"], self.names())   # where it stood

    def test_a_merges_replay_lets_a_runs_second_client_start_and_plays_the_rest_after(self):
        """600 scenarios on desktops kept the memory from an API probe, whose run had the phone and a server up."""
        did, kept = [], []
        change = SimpleNamespace(criteria=[{"id": str(n), "on": ["desktop"], "steps": [{}]} for n in range(1, 5)])
        first = SimpleNamespace(criteria=[{"id": "0", "on": ["desktop"], "steps": [{}]}])
        self.has, self.phone, probe = 3.5, ("check-release", ""), "apiprobe:1-2"

        def client(name, c, up, promise, left):
            if not up:
                memory.owe(promise)
                self.has -= 2
                did.append("desktop")
            return {"HD_DESKTOP": '{"port": "1", "account": "h1"}'}

        def clear(name):
            if did and did[-1] != "gone":
                self.has += 2
                did.append("gone")

        def run(argv, **_):
            did.append(argv[2].split("@")[0])
            if argv[2] == "b/1@desktop":
                self.start("check-release", who=probe, tier="P3", promise=True)
            return subprocess.CompletedProcess(argv, 0, f"ok {argv[2]}\n")

        def probes():
            self.until(lambda: "check-release" in self.began)
            did.append("the probe")
            self.has -= 2
            memory.owe(self.promises["check-release"])
            self.real(.2)   # the replay's place is the better one, and it waits
            self.has += 2
            self.ends("check-release")
        t = self.thread(probes)
        t.start()
        with mock.patch.multiple(replay, client=client, clear=clear), mock.patch.multiple(replay.server, built=mock.DEFAULT, up=mock.DEFAULT, STATE=self.d), \
                mock.patch.multiple(replay.facts, config=mock.DEFAULT, changes=lambda _: {"a": first, "b": change}), mock.patch.object(replay.subprocess, "run", run), \
                mock.patch.dict(os.environ, HD_LIVE="l", HD_PLACE="P1 0 0 1", HD_PASSED=f"{self.d}/ok/tree--"), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(0, replay.main(["a", "b"]))
            kept = sorted(f[6] for f in os.listdir(f"{self.d}/ok"))
        self.joined(t)
        self.assertEqual(["desktop", "a/0", "b/1", "gone", "the probe", "desktop", "b/2", "b/3", "b/4", "gone"], did)
        self.assertEqual(["a", "b"], kept)
        self.assertIn("the desktop and the server go, as the desktop of check-release as apiprobe:1-2 waits for what they hold with fewer scenarios: the 3 left are played after", self.said.getvalue())

    def windows(self, does):
        """A Windows whose one program is that script, of a folder of its own; n: how many launches there were, this one among them."""
        f = f"{self.d}/win/WindowsPowerShell/v1.0/powershell.exe"
        os.makedirs(os.path.dirname(f), exist_ok=True)
        with open(f, "w") as to:
            to.write(f'#!/bin/sh\necho >> {self.d}/launches; n=$(wc -l < {self.d}/launches)\n{does}\n')
        os.chmod(f, 0o755)
        for p in (mock.patch.object(memory.windows, "SYS", f"{self.d}/win"), mock.patch.object(memory, "free", FREE)):
            p.__enter__()
            self.addCleanup(p.__exit__, None, None, None)

    def test_a_launch_that_never_returns_holds_up_no_start(self):   # one powershell of 2 hours held memory.lock, and every replay behind it
        self.windows(f"[ $n = 1 ] && exec sleep 600; echo {50 * 2 ** 20}")
        self.start("a")
        self.until(lambda: self.began == ["a"])

    def test_a_run_that_windows_never_answers_holds_off_none_before_it(self):
        self.windows(f"[ -e {self.d}/answers ] || exec sleep 600; echo {50 * 2 ** 20}")
        self.start("hung", tier="P3")
        self.until(lambda: os.path.exists(f"{self.d}/launches"))
        with memory.locked():   # it waits for Windows and holds nothing
            pass
        with mock.patch.object(memory, "free", lambda: 50):
            self.start("b")
            self.until(lambda: self.began == ["b"])
        open(f"{self.d}/answers", "w").close()
        self.until(lambda: self.began == ["b", "hung"])   # it asked again

    def test_an_answer_from_before_a_client_took_its_memory_starts_none(self):
        asks, answer = threading.Event(), threading.Event()
        said = iter([4.9])

        def free():
            if (has := next(said, None)) is None:
                return self.has
            asks.set()
            answer.wait(10)
            return has
        with mock.patch.object(memory, "free", free):
            self.start("late")
            self.assertTrue(asks.wait(10))
            promise = memory.path(f"promise P2 1 1 1 {os.getpid()} {store.pid_start(os.getpid())} 1 other")
            open(promise, "w").close()   # another was promised, took it and logged in meanwhile
            os.remove(promise)
            self.has = 2.9
            answer.set()
            self.until(lambda: "the desktop of late waits for" in self.said.getvalue())
            self.assertEqual([], self.began)
            self.has = 50
            self.until(lambda: self.began == ["late"])

    def test_a_killed_start_holds_off_none(self):
        self.has = 4.9
        script = f"import sys, time; sys.path[:0] = {sys.path[:2]!r}; import memory; memory.free = lambda: 50; memory.room.building = lambda: False\nmemory.facts.turn = lambda *a: 'P2 1 1 1'\nwith memory.starting('desktop', 'killed'): print('in', flush=True); time.sleep(60)"
        p = subprocess.Popen([sys.executable, "-c", script], stdout=subprocess.PIPE, text=True)
        self.assertEqual("in\n", p.stdout.readline())
        self.start("b")
        self.until(lambda: "the desktop of b waits for" in self.said.getvalue())
        p.kill()
        p.wait()
        p.stdout.close()
        self.until(lambda: self.began == ["b"])

    def test_where_every_client_is_of_a_run_that_waits_the_last_gives_up_alone(self):
        self.there = [("desktop", "land-a", ""), ("desktop", "check-b", ""), ("desktop", "live", "x")]
        self.start("check-b")
        self.start("land-a", landing=True)
        self.real(.2)
        self.assertEqual({}, self.failed)   # x's may go
        self.builds = ["a build"]
        self.there.pop()
        self.real(.2)
        self.assertEqual({}, self.failed)   # what the build holds comes back
        self.builds = []
        self.until(lambda: self.failed)
        self.assertIn("this one's the desktop of check-b among them", self.failed["check-b"])
        self.there = [("desktop", "land-a", ""), ("desktop", "check-b", "")]   # not stopped yet, and its run waits no more
        self.real(.2)
        self.assertEqual(["check-b"], list(self.failed))
        self.there.pop()
        self.until(lambda: "land-a" in self.failed)   # its own alone hold it

    def test_a_check_does_not_wait_for_what_its_own_run_left_up(self):
        for there, name, who in ((("desktop", "x", ""), "check-x", ""), (("phone", "live", "y"), "live", "check-y"), (("desktop", "live", "z"), "check-z", "")):
            self.there = [there]
            self.start(name, who=who)
            self.until(lambda: name in self.failed)
            self.assertIn(memory.called(*there), self.failed.pop(name))
        self.has, self.phone = 50, ("live", "x")
        self.start("check-x", "phone")
        self.until(lambda: "stack/mobile.py stop live as x" in self.failed.get("check-x", ""))

    def test_one_that_holds_nothing_waits_on(self):   # what holds the memory is not the harness's
        self.start("a")
        self.real(.2)
        self.assertEqual(({}, []), (self.failed, self.began))


    def test_a_replay_that_needs_a_phone_and_a_desktop_is_let_in_once_both_fit(self):
        """2027-01-02, 50 minutes: a check held the phone (2.9 GB) and waited for its probe's desktop with 1.8 GB free, and two checks and a run with a server of its own up waited with it."""
        self.has = 1.8 + 2.9
        self.start("live", "phone", who="check-hub", promise=True, plays=3, also="desktop")
        self.until(lambda: "the phone of live as check-hub waits for Windows to have 5.9 GB free that nothing was promised: it has 4.7\n" in self.said.getvalue())
        self.start("roofs", "phone", who="check-roofs", promise=True, plays=9, also="desktop")
        self.servers = {"teleport"}
        self.start("teleport")
        self.until(lambda: self.began == ["teleport"])   # it holds a server the others wait for: first, though it came last
        self.real(.2)
        self.assertEqual(["teleport"], self.began)
        self.has = 5.9 + 2.0   # its desktop's are yet to be taken
        self.until(lambda: self.began == ["teleport", "live"])
        self.ends("teleport")
        self.has = 5.9
        promise = self.promises["live"]
        self.assertEqual(("phone", 4.9, "desktop"), memory.owed(promise))

        def beside(kind):
            return memory.starting(kind, "live", "check-hub")
        with mock.patch.dict(os.environ, HD_PROMISE=promise, HD_PLACE="P2 1 1 1"):
            with beside("phone"):
                self.assertEqual(("phone", 4.9, "desktop"), memory.owed(promise))   # the desktop's stay its own while the phone starts
        self.phone, self.has = ("live", "check-hub"), 3.0
        self.assertEqual(("desktop", 2.0, ""), memory.owed(promise))
        self.start("other")
        self.real(.2)
        self.assertNotIn("other", self.began)   # nor does another start take them while it plays its scenarios
        self.assertTrue(memory.fits(promise))
        self.has = 2.9
        self.assertFalse(memory.fits(promise))
        with mock.patch.dict(os.environ, HD_PROMISE=promise, HD_PLACE="P2 1 1 1"):
            with beside("desktop"):   # taken since it was asked: with its phone up it waits for nothing
                pass
            self.assertEqual(("", 0, ""), memory.owed(promise))

    def test_one_whose_server_is_up_still_waits_for_the_one_phone(self):
        self.has, self.phone, self.servers = 50, ("live", "x"), {"a"}
        self.start("a", "phone")
        self.until(lambda: "the phone of a waits for the phone of live as x to end" in self.said.getvalue())
        self.real(.1)
        self.assertEqual([], self.began)

    def test_what_wsl_holds_of_files_goes_back_before_a_start_waits(self):
        self.has, self.files = 1.8, 10.0
        self.start("a")
        self.until(lambda: self.began == ["a"])
        self.assertEqual([1.2], self.asked)   # what was missing, once
        self.assertIn("the desktop of a: WSL gives Windows 1.2 GB back, of files it held", self.said.getvalue())

    def test_a_wsl_that_has_nothing_to_give_is_asked_again_once_it_holds_a_gb_more(self):
        self.has, self.files = 1.8, 2.0
        self.start("first")
        self.start("second")   # the first alone asks
        self.until(lambda: self.asked)
        self.real(.3)
        self.assertEqual([1.2], self.asked)
        self.files = 3.5
        self.until(lambda: self.began == ["first"])

    def test_no_run_gives_up_while_wsl_has_files_to_give(self):
        self.has, self.files, self.there = 1.8, 10.0, [("desktop", "check-b", "")]   # its own alone is up
        self.start("check-b")
        self.until(lambda: self.began or self.failed)
        self.assertEqual((["check-b"], {}), (self.began, self.failed))

    def test_wsl_is_asked_again_only_once_what_it_gave_is_seen(self):
        with mock.patch.multiple(memory.wsl, cache=lambda: 9.0, back=lambda gb, free: 1.0):
            asks = memory.wsl.Asks()
            self.assertEqual([1.0, 0, 0, 0, 1.0], [asks.more(1.2, free) for free in (1.8, 1.4, 2.0, 2.4, 2.4)])   # lent, then coming back, then no more


class Wsl(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.did, self.free, self.files = [], 0.5, 6.0
        for p in (mock.patch.multiple(memory.wsl, cache=lambda: self.files, pieces=lambda size=0: self.free, drop=lambda gb: self.did.append(("drop", round(gb, 1))), join=lambda gb: self.did.append(("join", round(gb, 1)))),):
            p.__enter__()
            self.addCleanup(p.__exit__, None, None, None)

    def test_files_go_and_what_is_free_is_joined_within_what_stays_and_what_windows_lends(self):
        for files, lent, free, did in ((6.0, 0.5, 1.8, [("drop", 1.2), ("join", 1.7)]), (2.5, 0.5, 1.8, [("drop", 0.5), ("join", 1.7)]), (1.9, 0.5, 1.8, [("join", 1.7)]), (6.0, 1.0, 1.8, [("drop", 1.2)])):
            with self.subTest(files=files, lent=lent):
                self.did.clear()
                self.files, self.free = files, lent
                memory.wsl.back(1.2, free)
                self.assertEqual(did, self.did)


class Kernel(unittest.TestCase):
    """What the kernel is asked, and what it says."""
    def test_files_alone_are_asked_for_and_no_page_is_swapped(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(memory.wsl, "group", lambda: d):
            memory.wsl.drop(1.5)
            self.assertEqual(f"{3 * 2 ** 29} swappiness=0", open(f"{d}/memory.reclaim").read())
            with open(f"{d}/memory.stat", "w") as f:
                f.write(f"anon 7\nactive_file {2 ** 31}\ninactive_file {2 ** 30}\n")
            self.assertEqual(3.0, memory.wsl.cache())

    def test_only_pieces_the_kernel_hands_back_are_counted(self):
        said = {"/sys/module/page_reporting/parameters/page_reporting_order": "5\n", "/proc/buddyinfo": "Node 0, zone   Normal  262144 0 0 0 0 8192 0 0 0 512 0\n"}
        with mock.patch.object(memory.wsl, "read", said.get), mock.patch.object(memory.wsl.mmap, "PAGESIZE", 4096):
            self.assertEqual((2.0, 1.0), (memory.wsl.pieces(), memory.wsl.pieces(memory.wsl.HUGE)))

    def test_pages_are_held_only_while_a_gb_of_wsl_stays_free_and_the_kernel_finds_more(self):
        class Pages(bytearray):
            madvise = close = lambda self, *a: None
        for free, each, gb, n in ((1.3, .125, 9, 3), (9, .125, .5, 4), (9, 0, 9, 1), (0.9, .125, 9, 0)):   # free runs out; enough; the kernel finds none; too little from the start
            took = []
            kb = lambda path, name: len(took) * each if name == "AnonHugePages" else free - len(took) * .125
            with self.subTest(free=free, each=each), mock.patch.object(memory.wsl, "kb", kb), mock.patch.object(memory.wsl.mmap, "mmap", lambda *a: took.append(1) or Pages(64)):
                memory.wsl.join(gb)
                self.assertEqual(n, len(took))


class Read(unittest.TestCase):
    def test_what_windows_says_is_read_in_gb(self):
        with mock.patch.object(memory.windows, "windows", return_value="7854024\n"):
            self.assertAlmostEqual(7.49, memory.free(), 2)
        with mock.patch.object(memory.windows, "windows", return_value=""):
            self.assertRaisesRegex(memory.Failed, "does not say", memory.free)

    def test_a_phone_is_up_while_its_launcher_lives(self):
        with tempfile.TemporaryDirectory() as t, mock.patch.object(mobile, "ONE_PHONE", f"{t}/lock"), mock.patch.object(desktop, "every", return_value=[("3", "a", "b", "", "")]):
            self.assertEqual([("desktop", "a", "b")], memory.up())
            os.makedirs(d := f"{t}/live/mobile-check-x")
            open(f"{t}/lock", "w").write(d)
            self.assertEqual((), mobile.up())   # it waits for its own start
            for start, there in (store.pid_start(os.getpid()), ("live", "check-x")), (1, ()):
                open(f"{d}/launcher", "w").write(f"{os.getpid()} {start}")
                self.assertEqual(there, mobile.up())

    def test_a_client_that_could_not_start_for_it_is_exit_75(self):
        for client, a in (desktop, ["start", "x"]), (mobile, ["start", "x"]):
            with self.subTest(client.__name__), mock.patch.object(client, "start", side_effect=memory.Failed("Windows has 0.7 GB free")), mock.patch.object(desktop.room, "hold"), \
                    contextlib.redirect_stdout(io.StringIO()) as said:
                self.assertEqual((75, "Windows has 0.7 GB free\n"), (client.main(a), said.getvalue()))

    def test_both_clients_start_through_it(self):
        with tempfile.TemporaryDirectory() as t, mock.patch.object(memory, "starting", side_effect=memory.Failed("no memory")) as asked, mock.patch.object(desktop, "claim") as claim:
            self.assertRaisesRegex(memory.Failed, "no memory", desktop.start, "x", who="w")
            with mock.patch.multiple(mobile, ONE_PHONE=f"{t}/lock", directory=lambda *a: f"{t}/x/mobile", checked=lambda *a: None, boot=mock.DEFAULT, stop=mock.DEFAULT) as on, \
                    mock.patch.object(mobile.server, "labels", return_value={"hd.revision": "243"}), mock.patch.object(mobile.room, "hold"):
                self.assertRaisesRegex(memory.Failed, "no memory", mobile.start, "x", who="w", owner=0)
                on["boot"].assert_not_called()
            claim.assert_not_called()
            self.assertEqual([mock.call("desktop", "x", "w"), mock.call("phone", "x", "w", 1)], asked.call_args_list)


if __name__ == "__main__":
    unittest.main()
