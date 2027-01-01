"""A Windows program that never returns holds up nothing: it is asked again, or ends as the host's (REQUIREMENTS H7)."""
import os
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "harness"), os.path.join(ROOT, "stack")]
import desktop  # noqa: E402
import mobile  # noqa: E402
import mobile_login  # noqa: E402
import store  # noqa: E402
import windows  # noqa: E402


class Windows(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.d = d.name
        self.shows()
        for p in (mock.patch.multiple(windows, SYS=self.d, LOOK=.3), mock.patch.object(windows.subprocess, "Popen", self.launched)):
            p.__enter__()
            self.addCleanup(p.__exit__, None, None, None)
        self.all = []

    def launched(self, *a, real=subprocess.Popen, **k):
        self.all.append(real(*a, **k))
        return self.all[-1]

    def program(self, name, does):
        """n: how many launches of it there were, this one among them."""
        f = f"{self.d}/{name}"
        os.makedirs(os.path.dirname(f), exist_ok=True)
        with open(f, "w") as to:
            to.write(f"#!/bin/sh\necho >> {f}.n; n=$(wc -l < {f}.n)\n{does}\n")
        os.chmod(f, 0o755)
        return f

    def shows(self, *rows):
        """What Windows runs, as the look at it answers; $n: the look's number."""
        self.program("WindowsPowerShell/v1.0/powershell.exe", "\n".join(f'echo "{r}"' for r in ("4 0 0 other.exe", *rows)))

    def none_left(self):
        for p in self.all:
            self.assertIsNotNone(p.wait(10))

    def test_a_question_is_asked_again_and_the_first_answer_taken(self):
        ask = self.program("jps.exe", "[ $n -lt 3 ] && exec sleep 600; echo $n")
        self.assertEqual("3\n", windows.windows(ask))
        self.none_left()

    def test_what_answers_is_asked_once(self):
        ask = self.program("netstat.exe", "echo $n; exit $1")
        self.assertEqual("1\n", windows.windows(ask, "0"))
        self.assertRaisesRegex(windows.Failed, "netstat.exe: 2", windows.windows, ask, "3")
        self.assertEqual("3\n", windows.windows(ask, "3", ok=lambda rc: rc == 3))

    def test_a_launch_the_interop_dropped_is_made_again(self):
        for works in False, True:
            for i, said in enumerate(("UtilAcceptVsock:271", "accept4 failed 110")):
                ask = self.program(f"{works}{i}.exe", f'[ $n = 1 ] && {{ echo "{said}" >&2; exit 1; }}; echo $n')
                self.assertEqual("2\n", windows.windows(ask, works=works))

    def test_what_a_program_is_given_to_read_each_launch_reads(self):
        x = self.program("x", "[ $n = 1 ] && { echo UtilAcceptVsock >&2; exit 1; }; read -r text; echo got $text")
        self.assertEqual("got it\n", windows.ran(x, works=True, stdin="it\n").stdout)

    def test_a_work_that_windows_lost_or_that_does_nothing_ends_as_the_hosts(self):
        work = self.program("robocopy.exe", "exec sleep 600")
        for rows in (), (r"7 $((5000000 + n * 1000)) 2 robocopy.exe C:\\\\a C:\\\\b",):
            with self.subTest(rows=rows):
                self.shows(*rows)
                self.assertRaisesRegex(windows.Lost, "robocopy.exe: Windows does not end it", windows.windows, work, "C:\\a", "C:\\b", works=True)
                self.none_left()
        with open(f"{work}.n") as f:
            self.assertEqual(2, len(f.readlines()))   # one launch each: it may not run twice

    def test_a_work_that_goes_on_is_waited_for(self):
        work = self.program("robocopy.exe", "sleep 2; echo done")
        for row in "7 ${n}0000000 2 robocopy.exe a", "7 5 $n robocopy.exe a", "$n 5 2 robocopy.exe a":   # it computes; it reads or writes; another took its place
            self.shows(row)
            self.assertEqual("done\n", windows.windows(work, "a", works=True))

    def test_a_look_that_hangs_is_made_again(self):
        self.program("WindowsPowerShell/v1.0/powershell.exe", '[ $n = 1 ] && exec sleep 600; echo "4 0 0 other.exe"')
        self.assertRaises(windows.Lost, windows.windows, self.program("java.exe", "exec sleep 600"), works=True)

    def test_a_client_is_lost_only_where_windows_never_ran_it(self):
        for rows, lost in ((), True), (("7 5 2 java.exe -Dm=1",), False):   # one that runs may do nothing for a while
            self.shows(*rows)
            p = subprocess.Popen([self.program("java.exe", "exec sleep 600"), "-Dm=1", "a name with spaces"])
            look, end, got = windows.Look(p.args, p.kill), time.monotonic() + 1.5, False
            while not got and time.monotonic() < end:
                got = look.lost()
                time.sleep(.05)
            self.assertEqual((lost, lost), (got, got and p.wait(10) != 0))
            p.kill()
            p.wait()

    def test_a_phone_whose_start_was_killed_before_windows_ran_it_is_stopped(self):
        p = subprocess.Popen([self.program("emulator.exe", "exec sleep 600")])
        for f, text in {"serial": "emulator-5560", "launcher": f"{p.pid} {store.pid_start(p.pid)}", "emulator.pid": ""}.items():
            with open(f"{self.d}/{f}", "w") as to:
                to.write(text)
        with mock.patch.object(mobile, "holder", return_value=""):
            mobile.end(self.d)
        self.assertEqual(-9, p.wait(10))

    def test_an_adb_that_hangs_ends_as_the_hosts(self):
        with mock.patch.object(mobile_login, "ADB", self.program("adb.exe", "exec sleep 600")):
            self.assertRaises(mobile_login.Failed, mobile_login.device("emulator-5560"), "shell", "getprop")
        with mock.patch.object(mobile_login, "ADB", self.program("adb.exe", 'echo "$*"; echo no >&2; exit 1')):
            self.assertEqual("-s emulator-5560 get-state\nno\n", mobile_login.device("emulator-5560")("get-state"))

    def test_a_recording_whose_decoder_hangs_is_no_fault_of_the_change(self):
        run = f"{self.d}/run/1"
        os.makedirs(f"{run}/home/.rsprox/binary/x")
        for f, text in (f"{run}/owner", "v10:x 1 1"), (f"{run}/home/.rsprox/binary/x/login.bin", ""):
            with open(f, "w") as to:
                to.write(text)
        self.program("jdk/bin/java.exe", "exec sleep 600")
        with mock.patch.multiple(desktop, DESK=self.d, win=lambda p: p, compiled=lambda: ("", "")):
            self.assertRaises(windows.Lost, desktop.transcripts, "x")
        with open(f"{self.d}/jdk/bin/java.exe.n") as f:
            self.assertEqual(1, len(f.readlines()))   # not decoded again beside itself


if __name__ == "__main__":
    unittest.main()
