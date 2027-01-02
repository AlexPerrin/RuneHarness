"""The scripted sign-in on a mobile: each wait ends on a fact, and a screen it cannot name ends the start."""
import base64
import contextlib
import io
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "stack"))
from tests.sandbox import ContainerLog  # noqa: E402
import mobile  # noqa: E402
import mobile_login as ml  # noqa: E402

PKG = "org.example.app"   # any: the sign-in is told whose it is
GAME = PKG + "/com.jagex.android.MainActivity"
FIRST_RUN = "com.android.chrome/org.chromium.chrome.browser.firstrun.FirstRunActivity"
MARK = "12-26 10:00:00.000  50  50 I hd-login: start\n"
HOST = "12-26 10:00:00.500  100  101 I osrsrl  : jni: starting plugin host (8037536 byte jar)\n"   # logged before the app's window has the focus
READY = HOST + "12-26 10:00:00.900  100  101 I osrsrl  : jni: plugin host ready\n"
LOADING = '<node class="android.widget.ProgressBar" text="" resource-id="com.android.chrome:id/toolbar_progress_bar" bounds="[0,211][1080,216]" />'
UNREAD = "ERROR: could not get idle state."   # what uiautomator says in place of a dump
TOKEN = "I osrsrl-host: httpserver token 0a1b port 7780\n"
CYCLED = 2 * 'HTTP/1.1 200 OK {"result":{"content":[{"text":"{\\"gameState\\":\\"LOGIN_SCREEN\\"}"}]}}'
BATCH = ml.BATCH * '{\\"gameState\\":\\"UNKNOWN\\"}'   # the devtools' answer to a batch: each call in a cycle of its own
node = lambda cls, text, rid="", hint="", focused="false": f'<node class="{cls}" text="{text}" resource-id="{rid}" hint="{hint}" focused="{focused}" bounds="[0,100][200,200]" />'
BAR = node("android.webkit.WebView", "Sign in") + node("android.widget.TextView", "127.0.0.1:8443", "com.android.chrome:id/url_bar")


def form(user="", password="", focused=""):
    return BAR + node("android.widget.TextView", "Username ") + node("android.widget.TextView", "Password ") + node("android.widget.Button", "Sign in") + "".join(
        node("android.widget.EditText", v, hint=h, focused=str(focused == h).lower()) for h, v in (("Username", user), ("Password", password)))


def state(*lines, pid=100):
    names = {1: "UNKNOWN", 5: "UNKNOWN", 10: "LOGIN_SCREEN", 20: "LOGGING_IN", 25: "LOADING", 30: "LOGGED_IN", 11: "LOGIN_SCREEN_AUTHENTICATOR"}
    return "".join(f"12-26 10:00:01.000  {pid}  101 I osrsrl-host: " + (f"LoginIndex {-x}" if x <= 0 else f"GameStateChanged {names[x]} (raw {x}, local player false)") + "\n" for x in lines)


class Mobile:
    """adb on a mobile that shows one screen after another: (the log, the focused window, its dump, the focused app when another, its attached windows); a dump that is None failed. Read past the last, it fails the test: the start waited."""
    def __init__(self, *screens):
        self.screens, self.now, self.sent, self.stdin, self.devtools = list(screens), None, [], [], [CYCLED]
        self.batch, self.bar = BATCH, lambda: "the same text"

    def __call__(self, *a, stdin=None):
        cmd = " ".join(a)
        self.stdin += [stdin] if stdin else []
        if "pidof" in cmd:
            if not self.screens:
                raise AssertionError("the start waits on its last screen")
            self.now = self.screens.pop(0)
            return self.now if isinstance(self.now, str) else "100\n"
        self.sent.append(cmd)
        if "am start" in cmd:
            return "Status: ok"
        if "screencap" in cmd:
            return self.bar()
        if "run_batch" in cmd:
            return self.batch
        if "nc 127.0.0.1 7780" in cmd:
            return self.devtools.pop(0)
        if cmd == "logcat -d -s osrsrl-host:I":
            return TOKEN
        if cmd.startswith("logcat -d"):
            return self.now[0]
        if "dumpsys window" in cmd:
            window, front = self.now[1], self.now[3] if len(self.now) > 3 else self.now[1]
            return f"  mCurrentFocus={f'Window{{1752dac u0 {window}}}' if window else 'null'}\n  mFocusedApp=ActivityRecord{{86175833 u0 {front} t8}}\n" + "".join(self.now[4:])
        if "uiautomator" in cmd:
            return UNREAD if self.now[2] is None else "UI hierchary dumped to: /sdcard/ui.xml"
        if cmd.startswith("exec-out cat"):
            return "cat: /sdcard/ui.xml: No such file or directory" if self.now[2] is None else f"<hierarchy rotation=\"0\">{self.now[2]}</hierarchy>"
        return ""


class SignIn(unittest.TestCase):
    def setUp(self):   # no test waits for the machine's one phone, or stands in the queue before a run that does
        self.enterContext(mock.patch.multiple(mobile, alone=lambda d: contextlib.nullcontext(), memory=mock.Mock(starting=lambda *a: contextlib.nullcontext())))

    def run_on(self, *screens, browser=True, lost=False, devtools=None, batch=BATCH, bar=None):
        self.adb = Mobile(*screens)
        self.adb.batch, self.adb.bar = batch, bar or self.adb.bar
        self.adb.devtools = devtools or self.adb.devtools
        login = ml.Login(self.adb, PKG, "x", "1", "server-of-x")
        self.name = login.name
        with mock.patch.object(login, "seed"), mock.patch.object(login, "said", return_value=f"Game session lost: user='{login.name}'" if lost else ""), mock.patch.object(ml.server, "place", return_value="then"), mock.patch.object(ml.time, "sleep"), contextlib.redirect_stderr(io.StringIO()):
            return login.run(browser)

    def unknown(self, *screens, **kw):
        with self.assertRaises(ml.Unknown) as e:
            self.run_on(*screens, **kw)
        return str(e.exception)

    def test_chromes_first_run_page_ends_the_start_and_is_named(self):
        said = self.unknown((MARK + state(10, -30), FIRST_RUN, node("android.widget.Button", "Use without an account")))
        self.assertIn(FIRST_RUN, said)
        self.assertIn("Use without an account", said)

    def test_a_log_that_lost_the_starts_first_lines_ends_the_start(self):
        for log in ("", state(-10)):   # cleared, or rolled over: the game may stand on Play Now
            self.assertIn("no longer holds the start's first lines", self.unknown((MARK + state(5), GAME, ""), (log, GAME, ""), browser=False))

    def test_each_other_screen_it_cannot_name_ends_the_start(self):
        login, home = state(10, -30), "com.android.settings/com.android.settings.FallbackHome"
        for log, window, xml, front in (
                (login, "Application Not Responding: com.android.chrome", node("android.widget.Button", "Wait"), ml.TAB),
                (login, "com.google.android.permissioncontroller/x.GrantPermissionsActivity", "", "com.google.android.permissioncontroller/x.GrantPermissionsActivity"),
                (login, ml.TAB, BAR + node("android.widget.TextView", "502 Bad Gateway"), ml.TAB),
                (login, ml.TAB, form() + node("android.widget.TextView", "Save password?", "com.android.chrome:id/message_title"), ml.TAB),
                (state(5), home, "", home), (state(5), "", "", home),
                (state(11), GAME, "", GAME), (state(10, -39), GAME, "", GAME)):
            with self.subTest(window=window, log=log):
                self.assertIn(f"(activity {front})", self.unknown((MARK + log, window, xml, front)))

    def test_labels_that_cannot_be_read_are_no_empty_screen(self):
        login, shade = MARK + state(10, -30), "NotificationShade"
        for window in (ml.TAB, shade):
            with self.subTest(window=window):
                said = self.unknown(*[(login, window, None, ml.TAB)] * 2)
                self.assertIn(UNREAD, said)
                self.assertIn(f"{window} in front", said)
        self.assertIn(UNREAD, self.unknown((login, FIRST_RUN, None)))
        self.assertIn("without a label", self.unknown(*[(login, shade, "", ml.TAB)] * 2))
        # screens that owe nothing and take turns end too
        self.assertIn(UNREAD, self.unknown((login, ml.TAB, None), (login, ml.TAB, BAR), (login, ml.TAB, None)))

    def test_a_blank_page_is_waited_for_while_chrome_loads_it_alone(self):
        login = MARK + state(10, -30)
        self.assertIn("has loaded and shows nothing", self.unknown(*[(login, ml.TAB, BAR + LOADING)] * 5, *[(login, ml.TAB, BAR)] * 2))
        # a form is not tapped while its page still loads
        self.unknown(*[(login, ml.TAB, form() + LOADING)] * 3, *[(login, ml.TAB, form())] * 3)
        self.assertEqual(sum("input tap" in c for c in self.adb.sent), 1)

    def test_a_post_that_ended_on_the_form_ends_the_start(self):
        n = ml.Login(None, PKG, "x", "1", "").name
        p = ml.server.password(n)
        tab = lambda *a, more="": (MARK + state(10, -30), ml.TAB, form(*a) + more)
        sent = [tab(), tab("", "", "Username"), tab(n), tab(n, "", "Password"), tab(n, p, "Password")]
        self.assertIn("its post has ended", self.unknown(*sent, *[tab(n, p, more=LOADING)] * 4, tab(n, p), tab(n, p)))
        self.assertIn("401", self.run_on(*sent, tab(n, more=LOADING), tab(more=LOADING), tab()))

    def test_a_game_that_never_logs_a_state_ends_the_start(self):
        native = lambda text: MARK + f"12-26 10:00:00.400  100  100 E osrsrl  : {text}\n"
        for log, said in ((native("game: unknown build id; game-state hooks disabled"), "unknown build id"),
                          (native("client_thread: vtable slot 5 is 0x1, expected 0x2; not hooking"), "not hooking"),
                          (HOST + native("jni: Host.start threw"), "Host.start threw")):
            with self.subTest(said=said):
                self.assertIn(said, self.unknown((log, GAME, "")))
        self.assertIn("was not started", self.unknown(*[(MARK, GAME, "")] * 2, devtools=[""]))
        self.assertIn("ready and logged no game state", self.unknown(*[(MARK + HOST, GAME, "")] * 5, *[(MARK + READY, GAME, "")] * 2))
        self.assertIn("has no page", self.unknown(*[(MARK + state(10), GAME, "")] * 2))
        # a cycle that never ends is asked for twice
        self.assertIn("still in one cycle", self.unknown(*[(MARK + READY, GAME, "")] * 3, devtools=[ml.BUSY] * 2))

    def test_a_mobile_that_does_not_say_what_is_in_front_ends_the_start(self):
        class Mute(Mobile):
            def __call__(self, *a):
                return "adb.exe: device offline" if "dumpsys" in a else super().__call__(*a)
        with mock.patch(f"{__name__}.Mobile", Mute):
            self.assertIn("device offline", self.unknown((MARK + state(5), GAME, "")))

    def test_a_server_that_runs_no_more_ends_every_wait_on_it(self):
        login, answers = ml.Login(None, PKG, "x", "1", "server-of-x"), {"inspect": ("true\n", 0), "logs": ("", 0)}
        run = lambda a, **k: mock.Mock(stdout=answers[a[1]][0], stderr="", returncode=answers[a[1]][1])
        with mock.patch.object(ml.subprocess, "run", side_effect=run):
            self.assertFalse(login.lost("a line") or login.left("a line"))
            for answers["inspect"], answers["logs"] in ((("false\n", 0), ("", 0)), (("", 1), ("", 1)), (("true\n", 0), ("", 1))):
                for read in (login.lost, login.left):
                    with self.assertRaisesRegex(ml.Failed, "server-of-x does not run"):
                        read("a line")

    def test_a_game_that_hangs_in_any_state_ends_the_start(self):
        reads, held = ml.HUNG // ml.BATCH, ml.HUNG // ml.HELD
        for log in [MARK + READY + f"12-26 10:00:01.000  100  101 I osrsrl-host: GameStateChanged {n} (raw {r}, local player false)\n" for n, r in sorted(ml.STATES)] + [
                MARK + READY + state(10, -i) for i in sorted(ml.WAIT)]:
            with self.subTest(log=log.splitlines()[-1]):
                said = self.unknown(*[(log, GAME, "")] * reads)
                self.assertIn("the game hangs", said)
                self.assertIn(f"(activity {GAME})", said)
                self.assertEqual(self.adb.screens, [])   # not one read sooner
                self.assertIn("the game hangs", self.unknown(*[(log, GAME, "")] * held, batch=ml.BUSY))   # in one cycle that never ends
        said = self.unknown(*[(MARK + READY + state(5), GAME, "")] * 2, batch="")
        self.assertIn("devtools do not say that it runs", said)

    def test_a_game_that_still_moves_is_waited_for(self):
        reads, loading, texts = ml.HUNG // ml.BATCH, (MARK + READY + state(5), GAME, ""), iter(range(10**6))
        end = (MARK + READY + state(5, 30), GAME, "")
        self.assertEqual(self.run_on(*[loading] * 3 * reads, end, bar=lambda: str(next(texts) // (reads - 1))), "LOGGED_IN")   # its text changed just in time
        again = [(MARK + READY + state(*[20, 25] * n), GAME, "") for n in (1, 2, 3)]   # the same state, entered anew
        self.assertEqual(self.run_on(*[s for s in again for _ in range(reads - 1)], end), "LOGGED_IN")

    def test_every_wait_names_who_owes_the_next_screen(self):
        source = Path(ml.__file__).read_text()
        self.assertEqual(set(re.findall(r'"wait", "(\w+)"', source)), set(ml.OWED))
        self.assertNotIn('("wait",)', source)

    def test_a_tap_the_game_ignored_ends_the_start_once_a_cycle_ran_since(self):
        for index, name, browser in ((0, "Existing User", True), (12, "Accept", True), (10, "Play Now", False)):
            page = (MARK + state(10, -index), GAME, "")
            for devtools in ([CYCLED], [ml.BUSY, CYCLED]):   # busy: the page is not judged before the cycle ran
                with self.subTest(name=name, devtools=len(devtools)):
                    self.assertIn(f"asks again for the tap on {name}", self.unknown(*[page] * (2 + len(devtools)), browser=browser, devtools=devtools))
                    self.assertEqual((sum("input tap" in c for c in self.adb.sent), self.adb.screens), (1, []))
        self.assertIn("do not say that it ran on", self.unknown(*[page] * 3, browser=False, devtools=[""]))
        # a page read before the tap was handled: the next, read after the cycle, is the answer
        self.assertEqual(self.run_on(page, page, (MARK + state(10, -37, 20), GAME, ""), (MARK + state(30), GAME, ""), browser=False), "LOGGED_IN")
        self.assertEqual(self.run_on(page, page, "none\n", browser=False, devtools=[""]), "FAILED: the app died")

    def test_an_act_chromes_page_did_not_take_ends_the_start(self):
        n, tab = ml.Login(None, PKG, "x", "1", "").name, lambda *a: (MARK + state(10, -30), ml.TAB, form(*a))
        p = ml.server.password(n)
        typed = [tab(), tab("", "", "Username"), tab(n), tab(n, "", "Password")]
        for screens, said in (
                ([tab(), tab()], "asks again for the tap on Username field"),
                ([*typed[:2], tab("", "", "Username")], "Username holds '' after"),
                ([*typed[:2], tab(n[:4], "", "Username")], f"Username holds '{n[:4]}' after '{n}' was typed"),
                ([*typed, tab(n, p[:-1], "Password")], "Password holds 31 characters after 32 characters was typed"),
                ([*typed, tab(n, p, "Password"), tab(n, p, "Password")], "did not take the tap on Sign in")):
            with self.subTest(said=said):
                self.assertIn(said, self.unknown(*screens, screens[-1]))   # read once more: the first may be from before the page answered
                self.assertEqual(self.adb.screens, [])

    def test_a_window_over_the_field_is_named_and_gets_no_tap(self):
        bubble = lambda at, flags="NOT_FOCUSABLE WATCH_OUTSIDE_TOUCH", parent=ml.TAB: (
            f"  Window #7 Window{{b304e7d u0 PopupWindow:657f3ec}}:\n    mAttrs={{{at} gr=TOP START CENTER\n      fl={flags}\n"
            f"    mParentWindow=Window{{ee7569b u0 {parent}}} mLayoutAttached=true\n  Window #8 Window{{ee7569b u0 {parent}}}:\n    mAttrs={{(0,0)(fillxfill) sim\n")
        tab = lambda xml, *over: (MARK + state(10, -30), ml.TAB, xml, ml.TAB, *over)
        for at in ("(11,74)(598x161)", "(0,0)(fillxfill)"):   # the field's centre is 100,150
            said = self.unknown(*[tab(form(), bubble(at))] * 2)
            self.assertIn("PopupWindow:657f3ec lies over the Username field", said)
            self.assertFalse([c for c in self.adb.sent if "input tap" in c])
        # one that went, that lies beside the field, takes no touch or hangs on another window: the field is tapped, once
        for first in (bubble("(11,74)(598x161)"), ""):
            for over in ("", bubble("(11,374)(598x161)"), bubble("(11,74)(598x161)", "NOT_FOCUSABLE NOT_TOUCHABLE"), bubble("(11,74)(598x161)", parent=GAME)):
                with self.subTest(first=first, over=over):
                    self.unknown(tab(form(), first or over), tab(form(), over), *[tab(form(), over)] * 2)
                    self.assertEqual(1, sum("input tap" in c for c in self.adb.sent))
                    tap = next(i for i, c in enumerate(self.adb.sent) if "input tap" in c)
                    self.assertEqual("shell dumpsys window", self.adb.sent[tap - 1])   # read after the labels, whose reading takes seconds

    def test_chrome_shows_no_help_bubble(self):
        self.run_on((MARK + state(30), GAME, ""))
        self.assertIn("IPH_DemoMode:chosen_feature/none' > /data/local/tmp/chrome-command-line", "\n".join(self.adb.sent))

    def test_the_app_back_on_a_page_it_left_ends_the_start(self):
        first, left = (MARK + state(10, -10), GAME, ""), (MARK + state(10, -10, -37, -30), GAME, "")
        self.assertIn("asks again for the tap on Play Now", self.unknown(first, left, *[(MARK + state(10, -10, -37, -30, -10), GAME, "")] * 2, browser=False))

    def test_the_browsers_sign_in_goes_through_every_wait_to_logged_in(self):
        n, tab = ml.Login(None, PKG, "x", "1", "").name, lambda xml: (MARK + state(10, -30), ml.TAB, xml)
        p = ml.server.password(n)
        self.assertEqual(self.run_on(
            (MARK, "com.android.settings/com.android.settings.FallbackHome", "", GAME), (MARK + HOST, GAME, ""), (MARK + READY + state(1, 5), GAME, ""), (MARK + state(10, -12), GAME, ""),
            tab(BAR), tab(BAR + LOADING), tab(form() + LOADING), tab(form()), tab(form()), tab(form(focused="Username")), tab(form(n)), tab(form(n, focused="Password")), tab(form(n, p, "Password")), tab(form(n, p) + LOADING),
            tab(form(n, p) + node("android.widget.TextView", "Continue to Old School RuneScape?") + node("android.widget.Button", "Continue")),
            (MARK + state(10, -30), "", "", GAME), (MARK + state(10, -10), GAME, ""), (MARK + state(10, -37), GAME, ""), (MARK + state(20), GAME, ""),
            (MARK + state(20, 25), GAME, ""), (MARK + state(25, 30), GAME, "")), "LOGGED_IN")
        self.assertEqual(re.findall(r"input (\w+)", "\n".join(self.adb.sent)), ["tap", "tap", "text", "tap", "text", "tap", "tap", "tap"])
        self.assertEqual(([f"{n}\n", f"{p}\n"], []), (self.adb.stdin, [c for c in self.adb.sent if p in c]))   # a command line is anyone's to read

    def test_a_start_reads_its_own_process_alone_and_marks_the_log_before_the_app_is_stopped(self):
        old = state(10, -9, pid=90)   # the process the start stopped had logged after the mark
        self.assertEqual(self.run_on((MARK + old + HOST, GAME, ""), (MARK + old + state(30), GAME, ""), browser=False), "LOGGED_IN")
        order = [next(i for i, c in enumerate(self.adb.sent) if w in c) for w in ("logcat -c", "log -t", "force-stop", "am start")]
        self.assertEqual(order, sorted(order))

    def test_the_apps_death_the_mobiles_and_a_session_lost_before_logging_in_was_read_are_failed(self):
        self.assertEqual(self.run_on("none\n"), "FAILED: the app died")
        self.assertIn("does not answer", self.run_on("error: device 'emulator-5560' not found"))
        self.assertIn("lost", self.run_on((MARK + state(10, -10), GAME, ""), (MARK + state(20, 25), GAME, ""), browser=False, lost=True))

    def test_no_process_yet_behind_the_apps_activity_is_waited_for_and_none_behind_another_is_its_death(self):
        class Later(Mobile):   # a screen whose process is not there
            def __call__(self, *a):
                out = super().__call__(*a)
                return "none\n" if "pidof" in " ".join(a) and self.now[0] == "" else out
        with mock.patch(f"{__name__}.Mobile", Later):
            self.assertEqual(self.run_on(("", "", "", GAME), ("", GAME, ""), (MARK + state(30), GAME, ""), browser=False), "LOGGED_IN")
            self.assertEqual(self.run_on(("", "com.android.settings/com.android.settings.FallbackHome", "")), "FAILED: the app died")
            self.assertEqual(self.run_on((MARK + state(25), GAME, ""), ("", GAME, "")), "FAILED: the app died")

    def relog(self, *screens, out=(True,)):
        """What a relog of process 100 ends on, from the first screen on; out: whether the server has logged the character out, each time it is asked."""
        self.adb, out = Mobile(*screens[1:]), list(out)
        self.adb.now, self.adb.devtools = screens[0], ["{}"] * len(screens)
        login = ml.Login(self.adb, PKG, "x", "1", "server-of-x")
        said = lambda since: f"Logout: player={login.name} cause=client" * (since == "then" and (out.pop(0) if len(out) > 1 else out[0]))
        with mock.patch.object(login, "said", said), mock.patch.object(ml.server, "place", return_value="now"), mock.patch.object(ml.time, "sleep"), contextlib.redirect_stderr(io.StringIO()):
            return login.relog("100", "then")

    def test_a_running_app_signs_in_again_from_its_login_screen_or_out_of_the_game(self):
        game, page = (MARK + state(10, -10, -37, 30), GAME, ""), (MARK + state(10, -10, -37, 30, 10, -10), GAME, "")
        ends = [(page[0] + state(-37, 20), GAME, ""), (page[0] + state(-37, 20, 30), GAME, "")]
        for first, out, logouts in (([page, page], (True,), 0), ([page] * 4, (False, False, True), 0), ([game, game, page, page, page], (False, True), 2)):   # two reads of a game that its button has not left yet
            with self.subTest(logouts=logouts, out=out):
                self.assertEqual("LOGGED_IN", self.relog(*first, *ends, out=out))
                sent = "\n".join(self.adb.sent)
                self.assertEqual((logouts, 1), (sent.count("Logout"), sent.count("input tap 1197 540")))
                self.assertFalse(re.search("force-stop|am start|logcat -c", sent))
        self.assertIn("asked 50 times to log out", self.relog(*[game] * 60, out=(False,)))

    def test_a_logout_before_play_now_is_not_the_one_a_relog_waits_for_when_the_clock_was_set_back_between(self):
        log, page = ContainerLog(), (MARK + state(10, -10, -37, 30, 10, -10), GAME, "")

        def again(waits=0):
            adb = Mobile(*[page] * (1 + waits), (page[0] + state(-37, 20), GAME, ""), (page[0] + state(-37, 20, 30), GAME, ""))
            adb.now = page
            return adb
        login = ml.Login(None, PKG, "x", "1", "server-of-x")
        logout = lambda: log.say(f"Logout: player={login.name} cause=requested")
        with mock.patch.object(ml.subprocess, "run", log.docker), mock.patch.object(ml.time, "sleep") as sleep, contextlib.redirect_stderr(io.StringIO()):
            log.say("Login")
            first = ml.server.place("server-of-x")
            logout()
            log.clock -= 1.7   # Play Now is asked at a time before that logout's
            login.adb = again()
            self.assertEqual("LOGGED_IN", login.relog("100", first))
            log.say("Login")
            self.assertFalse(login.left(login.since))
            log.clock -= 60   # and the next logout is stamped before its Play Now
            login.adb, waited = again(waits=3), []
            sleep.side_effect = lambda s: waited.append(s) or len(waited) == 3 and logout()
            self.assertEqual("LOGGED_IN", login.relog("100", login.since))
            self.assertGreater(len(waited), 3)

    def test_another_process_than_the_one_that_was_signed_in_is_its_death(self):
        page = (MARK + state(10, -10), GAME, "")
        for screens in ([page, "200\n"], [page, page, "200\n"], [page, "none\n"]):
            for out in (True, False):
                self.assertEqual("FAILED: the app died", self.relog(*screens, out=(out,)))
        self.assertEqual("FAILED: the app died", self.run_on(page, "200\n", browser=False))

    def test_a_relog_is_of_the_phone_that_runs_as_its_sign_in_left_it(self):
        made = mock.Mock(pid="100", since="now", seeded="x who admin")
        with tempfile.TemporaryDirectory() as d, mock.patch.multiple(mobile, directory=lambda *a: d, up=lambda: ("x", "who")), mock.patch.object(ml, "Login", return_value=made) as login:
            Path(d, "serial").write_text("emulator-5560")
            Path(d, "package").write_text(PKG)
            mobile.keep(d, made)
            made.relog.return_value = "LOGGED_IN"
            self.assertEqual("", mobile.relog("emulator-5560"))
            self.assertEqual("x who admin", login.call_args.args[2])
            made.relog.assert_called_once_with("100", "now")
            made.relog.side_effect = ml.Unknown("the game hangs")   # the scenario's doing: a FAIL, where a start's is the host's
            self.assertEqual("the game hangs", mobile.relog("emulator-5560"))
            with self.assertRaisesRegex(mobile.Failed, "not the phone that runs"):
                mobile.relog("emulator-5562")

    def test_the_start_of_a_mobile_exits_75_and_keeps_its_picture_windows_and_log(self):
        png = b"\x89PNG\r\n\x1a\n and the rest"
        said = lambda *a: {"screencap -p | base64": base64.encodebytes(png).decode(), "dumpsys window; dumpsys input": "the windows"}.get(a[-1], "the log")
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()) as out, \
                mock.patch.multiple(mobile, directory=lambda *a: d, checked=mock.DEFAULT, boot=mock.DEFAULT, install=mock.DEFAULT, stop=mock.DEFAULT), \
                mock.patch.object(mobile.server, "labels", return_value={"hd.revision": "243", "hd.http": "1"}), \
                mock.patch.object(ml, "device", return_value=said), \
                mock.patch.object(ml.Login, "run", side_effect=ml.Unknown(f"{FIRST_RUN} in front")):
            Path(d, "package").write_text(PKG)   # its install's
            self.assertEqual(mobile.main(["start", "x"]), 75)
            self.assertEqual((Path(d, "failed.png").read_bytes(), Path(d, "failed.windows").read_text(), Path(d, "failed.logcat").read_text()), (png, "the windows", "the log"))
        self.assertIn(FIRST_RUN, out.getvalue())

    def test_an_administrators_mobile_is_one_before_its_login_and_an_ordinary_one_never_is(self):
        rights, logins, signed = {}, [], []   # Central's accounts, and what each login read of them

        def sql(_, statement):
            name = statement.split("lower(account_name) = '")[1].split("'")[0]
            if name in rights:
                rights[name] = "ADMINISTRATOR"
            return "1" if name in rights else ""

        def run(login, browser=False):
            with contextlib.suppress(ml.Refused):   # this phone keeps nothing written to it
                login.seed()
            logins.append(rights[login.name])
            signed.append(login.name)
            return "LOGGED_IN"
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()) as out, \
                mock.patch.multiple(mobile, directory=lambda *a: d, checked=mock.DEFAULT, boot=mock.DEFAULT, install=mock.DEFAULT, stop=mock.DEFAULT, plugins=mock.DEFAULT), \
                mock.patch.multiple(mobile.server, labels=lambda name: {"hd.revision": "243", "hd.http": "1"}, sql=sql), \
                mock.patch.object(ml, "device", return_value=lambda *a: "Success"), mock.patch.object(ml.Login, "run", run), \
                mock.patch.object(ml, "auth_state", lambda port, name: rights.setdefault(name, "PLAYER")):
            Path(d, "serial").write_text("emulator-5560")
            Path(d, "package").write_text(PKG)
            for words in (["start", "x", "admin"], ["start", "x"], ["again", "x", "admin"], ["again", "x"], ["start", "x", "admin", "as", "y"]):
                self.assertEqual(0, mobile.main(words), out.getvalue())
            self.assertEqual(["ADMINISTRATOR", "PLAYER", "ADMINISTRATOR", "PLAYER", "ADMINISTRATOR"], logins)
            self.assertEqual([f"LOGGED_IN x: serial emulator-5560 account {n}" for n in signed], out.getvalue().splitlines())   # the account a scenario names
            with mock.patch.object(mobile.server, "sql", return_value=""):   # an account Central does not hold is no administrator
                self.assertEqual(75, mobile.main(["start", "x", "admin"]))


if __name__ == "__main__":
    unittest.main()
