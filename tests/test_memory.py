"""A client starts once Windows has the memory for it, one after another (REQUIREMENTS H7)."""
import contextlib
import io
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "harness"), os.path.join(ROOT, "stack")]
import desktop  # noqa: E402
import memory  # noqa: E402
import mobile  # noqa: E402
import store  # noqa: E402


class Memory(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.d, self.has, self.there, self.builds, self.began, self.failed, self.going = d.name, 0.7, [], [], [], {}, {}
        self.said = io.StringIO()
        real = time.sleep
        for p in (mock.patch.dict(os.environ, HD_SLOTS=d.name), mock.patch.multiple(memory, free=lambda: self.has, up=lambda: self.there),
                  mock.patch.object(memory.time, "sleep", lambda s: real(.02)), mock.patch.object(memory.room, "scopes", lambda: self.builds),
                  mock.patch.object(memory.facts, "checks", lambda c: {f"check-{c}"}),
                  mock.patch.multiple(desktop, every=lambda: [(str(n), name, who, "", "") for n, (kind, name, who) in enumerate(self.there) if kind == "desktop"], marked=lambda n: ["1"]),
                  contextlib.redirect_stderr(self.said)):
            p.__enter__()
            self.addCleanup(p.__exit__, None, None, None)
        self.addCleanup(self.over)
        self.real = real

    def over(self):
        self.has, self.there = 99, []
        for t, ends in self.going.values():
            ends.set()
            t.join(10)

    def start(self, name, kind="desktop", who="", landing=False):
        """One that starts in a thread, in the queue when this returns; it is logged in once its event is set."""
        ends = threading.Event()

        def run():
            try:
                with memory.starting(kind, name, who):
                    self.began.append(name)
                    ends.wait(10)
            except memory.Failed as e:
                self.failed[name] = str(e)
        t = threading.Thread(target=run)
        self.going[name] = t, ends
        with mock.patch.dict(os.environ, {"HD_LANDING": "1"} if landing else {}):
            t.start()
            self.until(lambda: name in self.began or name in self.failed or any(memory.of(f)[1] == name for f in self.names()))

    def names(self):
        return os.listdir(f"{self.d}/starts") if os.path.isdir(f"{self.d}/starts") else []

    def until(self, true):
        end = time.monotonic() + 10
        while not true():
            self.assertLess(time.monotonic(), end, (self.began, self.failed, self.said.getvalue()))
            self.real(.01)

    def ends(self, name):
        t, ends = self.going[name]
        ends.set()
        t.join(10)

    def test_a_start_waits_for_what_its_kind_takes_and_one_gb_more(self):
        for kind, short, enough in (("desktop", 2.9, 3.0), ("phone", 3.8, 3.9)):
            with self.subTest(kind=kind):
                self.has = short
                self.start(kind, kind)
                self.until(lambda: f"the {kind} of {kind} waits for Windows to have {enough:.1f} GB free\n" in self.said.getvalue())
                self.real(.2)
                self.assertNotIn(kind, self.began)
                self.has = enough
                self.until(lambda: kind in self.began)
                self.ends(kind)
        self.assertEqual(2, self.said.getvalue().count("waits for"))   # once each, however long
        self.assertEqual([], self.names())

    def test_a_start_waits_until_the_one_before_is_logged_in(self):   # two at once each saw the same free memory
        self.has = 50
        self.start("a")
        self.until(lambda: self.began == ["a"])
        self.start("b")
        self.until(lambda: "the desktop of b waits for the desktop of a to be logged in" in self.said.getvalue())
        self.assertEqual(["a"], self.began)
        self.ends("a")
        self.until(lambda: self.began == ["a", "b"])

    def test_a_landing_goes_first_but_never_into_a_start(self):
        self.has = 50
        self.start("a")
        self.until(lambda: self.began == ["a"])
        self.start("check-b")
        self.start("land-c", landing=True)
        self.real(.2)
        self.assertEqual(["a"], self.began)
        self.ends("a")
        self.until(lambda: self.began == ["a", "land-c"])
        self.ends("land-c")
        self.until(lambda: self.began == ["a", "land-c", "check-b"])

    def test_a_killed_start_holds_off_none(self):
        self.has = 50
        script = f"import sys, time; sys.path[:0] = {sys.path[:2]!r}; import memory; memory.free = lambda: 50\nwith memory.starting('desktop', 'killed'): print('in', flush=True); time.sleep(60)"
        p = subprocess.Popen([sys.executable, "-c", script], stdout=subprocess.PIPE, text=True)
        self.assertEqual("in\n", p.stdout.readline())
        self.start("b")
        self.until(lambda: "waits for the desktop of killed" in self.said.getvalue())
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

    def test_one_that_holds_nothing_waits_on(self):   # what holds the memory is not the harness's
        self.start("a")
        self.real(.2)
        self.assertEqual(({}, []), (self.failed, self.began))


class Read(unittest.TestCase):
    def test_what_windows_says_is_read_in_gb(self):
        with mock.patch.object(desktop, "windows", return_value="7854024\n"):
            self.assertAlmostEqual(7.49, memory.free(), 2)
        with mock.patch.object(desktop, "windows", return_value=""):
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
            self.assertEqual([mock.call("desktop", "x", "w"), mock.call("phone", "x", "w")], asked.call_args_list)


if __name__ == "__main__":
    unittest.main()
