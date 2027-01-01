"""Signs the app on a mobile in to its server and taps Play Now (stack/mobile.py). Seeded: before the app's first start its saved
sign-in (AppAuth's SharedPreferences AuthState) is written by run-as with Central's own tokens and game session. Browser: the start
signs in at Central's form. Each step acts once on the screen it reads (the host's GameStateChanged and LoginIndex lines, the focused
window, the view labels), then waits for the next. It waits (OWED) only while something that is seen at work owes the next screen: the
system, the app, Chrome or the server. Any other screen it has no act for is read once more, as it may have been read halfway; the same
again is Unknown, with the activity in front, as is a screen it cannot name, one that did not take its tap or text, or a game that hangs
(HUNG). A read that failed is no screen. A refused login, a lost session or the app's death, which another process of it is too, fails.
relog is the same from an app that already runs: out by the button where it is in game, and in again from its login screen.
"""
import base64, collections, datetime, http.client, json, os, re, subprocess, sys, time, urllib.parse
from xml.sax.saxutils import escape

import desktop_login
import server
from server import Failed
from windows import ran

ADB = os.environ.get("ANDROID_SDK", "/mnt/c/Users/Alex/AppData/Local/Android/Sdk") + "/platform-tools/adb.exe"
CANVAS = {0: ("Existing User", 1370, 625), 12: ("Accept", 1027, 668), 10: ("Play Now", 1197, 540)}   # LoginIndex: the button that leaves it, on the AVD's 2400x1080 landscape canvas
HOME = "com.android.settings"   # FallbackHome: the prepared AVD has no launcher (track.sh avd)
# What a wait waits for: who owes the next screen, and the fact that ends the wait when it never comes.
OWED = {"focus": "the system gives the focus to the window of the activity it made the focused app; an activity whose process dies is no longer that",
        "process": "the system starts the process of the app's activity in front; one it cannot start is no longer in front",
        "host": "the app's plugin host starts: it logs that it is ready or what it threw",
        "game": "the game starts, signs in, connects, loads or reconnects: it logs its next state or page, its error page among them; the server logs a session lost, or runs no more; it hangs (HUNG)",
        "page": "Chrome draws its progress bar while a page loads: it ends with the page or with Chrome's own ERR_ page"}
WAIT = {30, 37}   # LoginIndex: the browser's sign-in or a connection, the connection to the world
STATES = {("UNKNOWN", 1), ("UNKNOWN", 2), ("UNKNOWN", 5), ("LOGGING_IN", 20), ("LOADING", 25), ("CONNECTION_LOST", 40)}
# A game that hangs logs nothing more while its cycles go on (one that asks for the same again and again) or stand still in one. Its own cycles
# are counted, 20 ms each, for as long as nothing it logs or draws of its loading moves. The client itself drops an update connection that is
# silent for 30 s and asks again (243.3, ELF 0x85ef18), and draws each loading step and its percentage (0x41bd48): twice those 30 s is a hang.
HUNG, BATCH, HELD = 3000, 50, 250   # cycles: a hang; those one read waits for; those a devtools call that timed out (BUSY, 5 s) stood for
STARTING = {1, 2, 5}   # raw states that draw the loading bar: its text names the step and the percentage
BAR = "f=/data/local/tmp/bar; screencap $f && for y in $(seq 500 4 540); do dd if=$f bs=4 skip=$((4 + y * 2400 + 1000)) count=400 2>/dev/null; done | md5sum; rm -f $f"   # on CANVAS's canvas, past screencap's 16 bytes
# The app's native lines, all of its library's load logged before its window has the focus: without the hook and the host no state is ever logged
HOST, READY = "osrsrl *: jni: starting plugin host", "osrsrl *: jni: plugin host ready"
UNHOOKED = r"osrsrl *: (debug\.osrsrl\.off=1.*|game: (?:library or build id not found|unknown build id).*|client_thread: .*(?:not hooking|failed).*|jni: .*threw.*|jni: could not .*)"
MAIN = "/com.jagex.android.MainActivity"
ACTIVITIES = lambda package: (package + MAIN, package + "/net.openid.appauth.")   # the game; AppAuth's, which open the browser and take its redirect
TAB = "com.android.chrome/org.chromium.chrome.browser.customtabs.CustomTabActivity"   # where AppAuth's browser sign-in is drawn
MARK = "hd-login"   # the log's first line of a start: while the log holds it, it holds every line of the app since
REFUSED = 9           # "Unexpected server response", Try again: a login response without a page of its own, or a failed reconnect after a lost connection
START_ERROR = 1000   # the app's start page "Error connecting to server": the host logs it as UNKNOWN (raw 1000), and nothing after it
CALL = lambda name, arguments: json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": arguments}})
STATE = CALL("get_client_state", {})
CYCLES = CALL("run_batch", {"steps": [{"tool": "get_client_state"}] * BATCH})   # one after another, each answered at the end of a cycle of its own
LOGOUT = CALL("invoke_menu_action", {"param0": -1, "param1": desktop_login.LOGOUT_BUTTON, "type": "CC_OP", "identifier": 1, "option": "Logout"})
ASKS = desktop_login.ASKS * desktop_login.READS   # seconds a fight may keep the player in, asked once each
BUSY = "Timed out waiting for the client thread"   # the devtools' answer while one cycle of the game takes over 5 s
FORM = ("Username", "Password", "Sign in")   # Central's sign-in form (no dev account): each mobile its slug's own account, never one shared (a second login of one account is refused Duplicate)
# Chrome's command line. Its first run is off, and so are its help bubbles (chosen_feature: the one that may show, a name none has): up to once a
# day one of them points at the tab's Minimise button, a window of its own that lies over Username and takes the tap meant for it (IPH_CCTMinimized)
CHROME = "chrome --disable-fre --no-first-run --no-default-browser-check --enable-features=IPH_DemoMode:chosen_feature/none"
# Chrome's message before it opens the app for a redirect it no longer counts as the user's (the post's answer came more than 15 s after
# the tap): "Continue to Old School RuneScape?" with its button Continue, removed unanswered after 10 s (logcat: reason 3, its timer)
ASK, ASKED_OUT = "Continue", "cr_MessageQueueManager: Removed message with ID \\d+ and key \\S+ from queue because of reason 3"


CLIENT, REDIRECT = "com_jagex_auth_mobile_android_osrs", "com.jagex.mobilesdk.android.osrs:/oauth2redirect"   # the app's AppAuth client (logcat's Authorization Request); what the form's post here names, Central takes any


def central(port, path, body, **headers):
    """(status, Location, body) of a POST to the server's Central, its redirect not followed (the app's redirect URI is no http one)."""
    c = http.client.HTTPConnection("127.0.0.1", int(port), timeout=30)
    c.request("POST", path, body, {"Content-Type": "application/x-www-form-urlencoded", **headers})
    r = c.getresponse(); out = r.status, r.getheader("Location", ""), r.read(); c.close()
    return out


def auth_state(port, name):
    """The app's saved sign-in of `name` (ta.m: SharedPreferences AuthState, key state): Central's form post, code, tokens and game session, as the app's sign-in makes them."""
    form = lambda **f: urllib.parse.urlencode(f).encode()
    st, loc, _ = central(port, "/oauth2/auth", form(username=name, password=server.password(name), redirect_uri=REDIRECT, client_id=CLIENT, state="up"))   # its first sign-in registers the account
    code = urllib.parse.parse_qs(urllib.parse.urlsplit(loc).query).get("code", [""])[0]
    if st != 302 or not code:
        raise Refused(f"Central refused the sign-in of {name} ({st})")
    st, _, b = central(port, "/oauth2/token", form(grant_type="authorization_code", code=code, client_id=CLIENT))
    t = json.loads(b) if st == 200 else {}
    st, _, b = central(port, "/game-session/v1/sessions", json.dumps({"idToken": t.get("id_token", "")}).encode(), **{"Content-Type": "application/json"})
    if st != 200:
        raise Refused(f"Central opened no game session for {name} ({st}: {b[:200]!r})")
    exp = json.loads(base64.urlsafe_b64decode(t["id_token"].split(".")[1] + "==="))["exp"] * 1000   # the app's identity_token_expires: the token's exp
    state = {"version": "1.0", "access_Token": t["access_token"], "token_expires": int(time.time() * 1000) + t["expires_in"] * 1000, "refresh_Token": t["refresh_token"],
             "identity_Token": t["id_token"], "identity_token_expires": exp, "session_Id": json.loads(b)["sessionId"]}
    return ("<?xml version='1.0' encoding='utf-8' standalone='yes' ?>\n<map>\n    <string name=\"state\">"
            + escape(json.dumps(state, separators=(",", ":")), {'"': "&quot;"}) + "</string>\n</map>\n")


class Refused(Exception):
    pass


class Unknown(Failed):
    """A screen the sign-in cannot name: nothing about the app or the change, so exit 75 wherever it is met."""


# state, raw, index: the app's last GameStateChanged and LoginIndex. window, front: the focused window and the focused app's activity.
# shown: the labels of a window not the app's {text: centre}, without Chrome's toolbar; fields: its text fields; loading: Chrome's progress
# bar is drawn; unread: why they could not be read. asked_out: Chrome's message removed by its timer. whole: the log still holds the start's
# first line. moves: how many states and pages were logged. host: the plugin host's start as the app logged it: "", HOST, READY, or the line that says it never will.
# package: the app's. over: the windows attached to the focused one, each {name: (left, top, right, bottom)}: they take the taps that land on them.
Screen = collections.namedtuple("Screen", "state raw index window front shown fields loading unread asked_out whole host moves package over", defaults=("", None, -1, "", "", {}, {}, False, "", False, True, "", 0, "", {}))


def device(serial):
    """adb on that mobile: a call's output. stdin: what the call reads there, as no command line here or on Windows may show it."""
    def adb(*a, stdin=None):
        r = ran(ADB, "-s", serial, *a, works=True, stdin=stdin)
        return (r.stdout + (r.stderr if r.returncode else "")).replace("\r", "")
    return adb


def devtools(adb, body, times=1):
    """What the game's devtools answer to that call, made so many times one after another; '' when they do not."""
    auth = re.findall(r"httpserver token (\w+) port (\d+)", adb("logcat", "-d", "-s", "osrsrl-host:I"))
    if not auth:
        return ""
    token, port = auth[-1]
    head = "\\r\\n".join(("POST /mcp HTTP/1.1", f"Host: 127.0.0.1:{port}", "Content-Type: application/json", "Accept: application/json, text/event-stream",
                          f"Authorization: Bearer {token}", f"Content-Length: {len(body)}", "Connection: close", "", ""))
    return adb("shell", "; ".join([f"printf '{head}%s' '{body}' | nc 127.0.0.1 {port}"] * times))


def cycled(adb):
    """Whether the game ran a whole cycle since the call: True, None while it is busy in one, False when its devtools do not answer. The
    devtools answer at the end of a cycle, after the host logged its page: the first answer's cycle may have begun before the call, the second's did not."""
    said = devtools(adb, STATE, 2)
    return True if said.count("gameState") == 2 else None if BUSY in said else False


def cycles(adb):
    """How many cycles the game ran for this call, one it is busy in counted by how long it took; 0 when its devtools do not answer."""
    said = devtools(adb, CYCLES)
    return said.count("gameState") + HELD * (BUSY in said)


def views(xml):
    """The window's labels {text: centre}, without Chrome's address bar and the page's title, and its text fields {hint: (text, focused, x, y)}."""
    nodes = [dict(re.findall(r'([\w-]+)="([^"]*)"', n)) for n in re.findall(r"<node ([^>]*)>", xml)]
    centre = lambda n: tuple((a + b) // 2 for a, b in zip(*[map(int, p) for p in re.findall(r"(\d+),(\d+)", n["bounds"])]))
    label = lambda n: (n.get("text", "").strip() and "bounds" in n and n.get("class") not in ("android.widget.EditText", "android.webkit.WebView")
                       and n.get("resource-id") != "com.android.chrome:id/url_bar")
    return ({n["text"].strip(): centre(n) for n in nodes if label(n)},
            {n["hint"]: (n.get("text", ""), n.get("focused") == "true", *centre(n)) for n in nodes if n.get("class") == "android.widget.EditText" and n.get("hint")})


def labels(adb):
    """(labels, text fields, whether Chrome's progress bar is drawn, why they could not be read) of the focused window."""
    said = adb("shell", "rm -f /sdcard/ui.xml; uiautomator dump /sdcard/ui.xml")   # a dump that fails leaves none, not the last screen's
    xml = adb("exec-out", "cat", "/sdcard/ui.xml")
    if "</hierarchy>" not in xml:
        return {}, {}, False, "its labels could not be read: " + (" ".join((said if "dumped to" not in said else xml).split()) or "uiautomator said nothing")
    return *views(xml), 'resource-id="com.android.chrome:id/toolbar_progress_bar"' in xml, ""


def attached(windows, window):
    """{name: (left, top, right, bottom)} of the windows that dumpsys says hang on that one and take touches."""
    out = {}
    for w in re.split(r"(?m)^  (?=Window #\d+ Window\{)", windows)[1:]:
        at = re.search(r"mAttrs=\{\((-?\d+),(-?\d+)\)\((\w+)x(\w+)\)", w)
        if at and re.search(r"mParentWindow=Window\{\S+ \S+ " + re.escape(window) + r"\}", w) and "NOT_TOUCHABLE" not in w:
            x, y = int(at[1]), int(at[2])
            out[re.search(r"u0 ([^}]*)", w)[1]] = (x, y, *(a + int(n) if n.isdigit() else float("inf") for a, n in ((x, at[3]), (y, at[4]))))   # fill, wrap: no size of its own
    return out


def screen(adb, pids, package):
    """What the mobile shows, the app's lines those of its running process."""
    log = adb("logcat", "-d", "-v", "threadtime", "-s", "osrsrl-host:I", "osrsrl:I", "cr_MessageQueueManager:W", MARK + ":I")
    said = "\n".join(l for l in log.splitlines() if l.split()[2:3] and l.split()[2] in pids)
    st = re.findall(r"GameStateChanged (\w+)(?: \(raw (-?\d+))?", said); ix = re.findall(r"LoginIndex (\d+)", said)
    never = re.search(UNHOOKED, said)
    host = READY if re.search(READY, said) else never[1] if never else HOST if re.search(HOST, said) else ""
    windows = adb("shell", "dumpsys", "window")
    if "mCurrentFocus=" not in windows or "mFocusedApp=" not in windows:
        raise Unknown("the mobile does not say which window is in front: " + (" ".join(windows.split())[:300] or "dumpsys said nothing"))
    window = re.search(r"mCurrentFocus=Window\{\S+ \S+ ([^}]*)\}", windows); front = re.search(r"mFocusedApp=ActivityRecord\{\S+ \S+ (\S+)", windows)
    window, front = window[1] if window else "", front[1] if front else ""
    pkg, _, name = front.partition("/")
    ours = window.startswith(package + "/") or not window
    shown = ({}, {}, False, "") if ours else labels(adb)
    over = {} if ours else attached(adb("shell", "dumpsys", "window"), window)   # after the labels, which take seconds: the last that is read before the tap
    return Screen(st[-1][0] if st else "", int(st[-1][1]) if st and st[-1][1] else None, int(ix[-1]) if ix else -1, window, f"{pkg}/{pkg}{name}" if name.startswith(".") else front,
                  *shown, bool(re.search(ASKED_OUT, log)), MARK in log, host, len(st) + len(ix), package, over)


def typed(field, name):
    """What the form's field is to hold for that account."""
    return server.password(name) if field == FORM[1] else name


def held(field, text):
    """What it holds, as a message may say it."""
    return f"{len(text)} characters" if field == FORM[1] else repr(text)


def form(lab, fields, name, posted, asked_out=False, loading=False):
    """Central's form, once its page has loaded: each field tapped, the name or the password typed into it, both read back
    holding it, then Sign in; after the post the form leaves, or Chrome asks to continue to the app (Continue); a validation tooltip, the form
    again with both fields empty (Central's 401) or Chrome's ask gone unanswered is FAILED naming it. A page that took the tap on Sign in
    moved the focus from Password to it, before the post is answered."""
    tip = next((t for t in lab if t.startswith("Please ")), None)   # Chrome's validation tooltip: the form did not post
    if tip:
        return ("fail", f"Central's form did not post: {tip}")
    if posted:   # the posted page stays drawn (its fields part cleared) until the redirect hands the app the code; Central's 401 is the same form, both fields empty
        if ASK in lab and any(t.startswith("Continue to ") for t in lab):
            return ("tap", f"Chrome's {ASK} to the app", *lab[ASK])
        if asked_out:
            return ("fail", "Chrome's message asking to continue to the app after Sign in went unanswered (removed by its timer): the redirect never reaches the app")
    if loading:
        return ("wait", "page")
    if posted:
        if not any(fields.get(f, ("",))[0] for f in FORM[:2]):
            return ("fail", f"Central answered its sign-in of {name} with its form again (401)")
        return ("again", f"the page did not take the tap on {FORM[2]}") if fields.get(FORM[1], ("", False))[1] else ("again", "its post has ended and the form is still there")
    for f in FORM[:2]:
        if f not in fields:
            return ("fail", f"Central's form has no {f} field: {', '.join(lab)}")
        text, focused, x, y = fields[f]
        if text == typed(f, name):
            continue
        if not focused:
            return ("tap", f"{f} field", x, y)
        if text and not typed(f, name).startswith(text):
            return ("fail", f"Central's {f} field holds {held(f, text)}, not {held(f, typed(f, name))}")
        return ("type", f)
    return ("tap", FORM[2], *lab[FORM[2]])


def step(s, name="", posted=False, lost=False, browser=True):
    """The action on one screen: ('done',), ('wait', who owes the next: OWED), ('again', why nobody does), ('tap', name, x, y), ('type', field),
    ('fail', why) or ('unknown', why).
    lost: the game server logged this start's session lost (the app may sit in LOADING after it with no end).
    browser False: the start is seeded signed in (seed), Play Now its one tap; a sign-in screen or the browser is FAILED."""
    if s.state == "LOGGED_IN":
        return ("done",)
    if lost:
        return ("fail", f"the game server lost {name}'s session while the app was {s.state}")
    if s.raw == START_ERROR:
        return ("fail", "the app's start error page 'Error connecting to server' (gameState 1000)")
    if not s.whole:
        return ("unknown", "the device's log no longer holds the start's first lines, so the app's state cannot be read")
    if not browser and (s.window.startswith("com.android.chrome/") or (s.state == "LOGIN_SCREEN" and s.index in (0, 12))):
        return ("fail", f"the app asks to sign in ({s.window} LoginIndex {s.index}): it did not take its seeded sign-in")
    if s.window == TAB:
        return chrome(s, name, posted)
    ours = s.front == TAB or s.front.startswith(ACTIVITIES(s.package))
    if s.window.partition("/")[0] in ("", HOME):   # between two windows
        return ("wait", "focus") if ours else ("unknown", "neither the app nor its sign-in is in front")
    if ours and not s.shown and (s.window.startswith("com.android.systemui/") or s.window == "NotificationShade"):
        return ("again", s.unread or "a window of the system without a label")
    if not s.window.startswith(ACTIVITIES(s.package)):
        return ("unknown", s.unread or "a window that is no part of the sign-in")
    if not s.state:
        if s.host == HOST:
            return ("wait", "host")
        if s.host in ("", READY):
            return ("again", "the app's plugin host is ready and logged no game state" if s.host else "the app's window is there and its plugin host was not started")
        return ("unknown", f"the app never logs its game state: {s.host}")
    if s.state != "LOGIN_SCREEN":
        return ("wait", "game") if (s.state, s.raw) in STATES else ("unknown", "a game state that is no part of the sign-in")
    if s.index == REFUSED:
        return ("fail", "the server answered the login or its reconnect unexpectedly (LoginIndex 9)")
    if s.index in CANVAS:
        return ("tap", *CANVAS[s.index])
    if s.index == -1:
        return ("again", "the login screen has no page")
    return ("wait", "game") if s.index in WAIT else ("unknown", "a login screen that is no part of the sign-in")


def chrome(s, name, posted):
    """Chrome's tab: Central's form, or a page that still loads."""
    if s.unread:
        return ("again", s.unread)
    if err := next((t for t in s.shown if re.search(r"ERR_[A-Z_]+", t)), None):
        return ("fail", f"the browser's sign-in: {err}")
    tip = any(t.startswith("Please ") for t in s.shown)
    if all(l in s.shown for l in FORM) and (posted or tip or set(s.shown) == set(FORM)):
        act = form(s.shown, s.fields, name, posted, s.asked_out, s.loading)
        by = next((n for n, (l, t, r, b) in s.over.items() if act[0] == "tap" and l <= act[2] < r and t <= act[3] < b), None)
        return ("again", f"Chrome's window {by} lies over the {act[1]} and takes its tap") if by else act
    if s.loading:
        return ("wait", "page")
    return ("unknown", "a page or a prompt that is not Central's form alone") if s.shown else ("again", "a page that has loaded and shows nothing")


DIED = "FAILED: the app died"
now = lambda: datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")


class Login:
    def __init__(self, adb, package, server_name, port, container, registered=None):   # registered: called with the account's name between its sign-in and the app's start
        self.adb, self.package, self.port, self.container, self.registered = adb, package, port, container, registered
        self.seeded, self.name = server_name, server.account(server_name, "m")
        self.pid = self.since = ""   # the app's process, and when it was last asked to play (UTC ISO)

    def said(self, since):
        """The game server's log since then (UTC ISO). A server that runs no more owes nothing, and an unread log says nothing."""
        docker = lambda *a: subprocess.run(["docker", *a], capture_output=True, text=True, errors="replace")
        up, r = docker("inspect", "-f", "{{.State.Running}}", self.container), docker("logs", "--since", since + "Z", self.container)
        if up.stdout.strip() != "true" or r.returncode:
            raise Failed(f"{self.container} does not run: {(up.stderr.strip() or r.stderr.strip() or 'it has stopped')[-300:]}")
        return r.stdout + r.stderr

    def lost(self, since):
        """The game server logged the account's session lost since then."""
        return f"Game session lost: user='{self.name}'" in self.said(since)

    def left(self, since):
        """The game server logged the account out since then: until it has, its next login is refused Duplicate."""
        return f"Logout: player={self.name}" in self.said(since)

    def seed(self):
        xml = auth_state(self.port, self.name)
        if self.registered:
            self.registered(self.name)
        self.adb("shell", f"run-as {self.package} sh -c 'mkdir -p shared_prefs && echo {base64.b64encode(xml.encode()).decode()} | base64 -d > shared_prefs/AuthState.xml'")
        if self.adb("shell", f"run-as {self.package} cat shared_prefs/AuthState.xml") == xml:
            return
        # a release is not debuggable, so run-as is refused: where adbd runs as root (a sampled start), written as the app's own file
        d, b64 = f"/data/data/{self.package}", base64.b64encode(xml.encode()).decode()
        self.adb("shell", f"mkdir -p {d}/shared_prefs && echo {b64} | base64 -d > {d}/shared_prefs/AuthState.xml && chown -R $(stat -c %u:%g {d}) {d}/shared_prefs && restorecon -R {d}/shared_prefs")
        if self.adb("shell", f"cat {d}/shared_prefs/AuthState.xml") != xml:
            raise Refused("neither run-as nor root wrote the app's saved sign-in")

    def stopped(self, s, why):
        """The line that ends a start: what is in front, and why the sign-in cannot go on from it."""
        return (f"the sign-in cannot go on from its screen: {s.window or s.front or 'no window'} in front (activity {s.front or 'none'}), the app {s.state or 'silent'}"
                f"{'' if s.raw is None else f' (raw {s.raw})'} LoginIndex {s.index}: {why}{': ' * bool(s.shown)}{', '.join(s.shown)}")

    def pids(self):
        return self.adb("shell", f"pidof {self.package} || echo none").split()

    def relog(self, pid, since):
        """As run, in the app's process `pid`, which was last asked to play at `since`, from where it stands."""
        self.pid, asked = pid, 0
        # the character is out once the app says so and the server too: a session lost by any other way than the button is kept some seconds
        while (playing := screen(self.adb, [pid], self.package).state == "LOGGED_IN") or not self.left(since):
            if self.pids() != [pid]:
                return DIED
            if playing:
                if asked == ASKS:
                    return f"FAILED: the server kept the player in, asked {ASKS} times to log out"
                devtools(self.adb, LOGOUT)
                asked += 1
            time.sleep(1)
        return self.goes_on(now())

    def run(self, browser=False):
        """LOGGED_IN, or FAILED: why; Unknown on a screen it cannot name."""
        adb = self.adb
        # the log is emptied and marked before the app is stopped: whatever starts the app again, its process is younger than the mark
        begun = now()
        adb("logcat", "-G", "16M")
        adb("logcat", "-c")
        adb("shell", "log", "-t", MARK, "start")
        adb("shell", "am", "force-stop", self.package)
        try:
            if browser:   # Chrome reads its command line from here as the debug app alone: a new profile opens on Central's form, not its first run
                adb("shell", f"echo '{CHROME}' > /data/local/tmp/chrome-command-line; am set-debug-app --persistent com.android.chrome")
            else:
                self.seed()
        except (Refused, OSError) as e:
            return f"FAILED: {e}"
        r = adb("shell", "am", "start", "-W", "-n", self.package + MAIN)   # by component: the launcher filter has no DEFAULT category
        if "Status: ok" not in r and "Status: timeout" not in r:   # timeout: started, its first frame slower than -W waits
            return "FAILED: the app did not start: " + r.strip()
        return self.goes_on(begun, browser)

    def goes_on(self, begun, browser=False):
        """The screens from there to the game."""
        adb = self.adb
        # done: the acts of this start. asked: the screens read once more since the last act or wait, with what cycled said
        # still: what the game waits in, and for how many of its cycles nothing of it moved
        done, asked, posted, since, waits, still = set(), {}, False, None, "", (None, 0)
        while True:
            pids = self.pids()
            if not pids or pids != ["none"] and not all(p.isdigit() for p in pids):
                return "FAILED: the mobile does not answer: " + " ".join(pids)
            if self.pid and pids != [self.pid]:
                return DIED
            s = screen(adb, pids, self.package)
            if pids == ["none"]:   # none yet: right after an update the system holds the app's activity in front and starts its process later
                if not s.front.startswith(ACTIVITIES(self.package)):
                    return DIED
                act = ("wait", "process")
            else:
                self.pid, lost = pids[0], self.lost(since or begun)
                act = step(s, self.name, posted, lost and bool(since) and s.state in ("LOGGING_IN", "LOADING"), browser)
            if act[0] == "again" or act[:2] in done:   # one act a start: a second tap toggles panels, a second typing doubles the name
                # input returns once the window has the event, before its page or the game has answered it: the screen is read once more, the
                # game's after it ran a whole cycle; a game busy in one is asked again once
                if act[:2] not in asked:
                    cycle = cycled(adb) if s.window.startswith(ACTIVITIES(self.package)) else True
                    asked["busy" if cycle is None and "busy" not in asked else act[:2]] = cycle
                    time.sleep(1)
                    continue
                why = (act[1] if act[0] == "again" else f"{act[1]} holds {held(act[1], s.fields.get(act[1], ('',))[0])} after {held(act[1], typed(act[1], self.name))} was typed" if act[0] == "type"
                       else f"it asks again for the tap on {act[1]}")
                act = ("unknown", why + {False: ", and the game's devtools do not say that it ran on since", None: ", and the game is still in one cycle"}.get(asked.get(act[:2], True), ""))
            if act[0] == "done":
                return "LOGGED_IN"
            if act[0] == "fail":
                return "FAILED: " + act[1]
            if act[0] == "unknown":
                raise Unknown(self.stopped(s, act[1]))
            if act == ("wait", "game"):
                at = (s.state, s.raw, s.index, s.moves, adb("shell", BAR) if s.raw in STARTING else "")
                n = cycles(adb)
                if not n:   # they are up before the host is ready, and it logs no state before that: asked once more
                    if "cycles" in asked:
                        raise Unknown(self.stopped(s, "the game's devtools do not say that it runs"))
                    asked["cycles"] = n
                    time.sleep(1)
                    continue
                still = (at, n + (still[1] if still[0] == at else 0))
                if still[1] >= HUNG:
                    raise Unknown(self.stopped(s, f"the game hangs: {still[1]} of its cycles went by and it logged no other state or page"
                                                  f"{', its loading text the same' * (s.raw in STARTING)}"))
            else:
                still = (None, 0)
            asked = {}
            if act[0] == "wait" and act[1] != waits:
                waits = act[1]
                print(f"waits: {OWED[waits]}", file=sys.stderr, flush=True)
            if act[0] in ("tap", "type"):
                print(f"{s.state} LoginIndex {s.index} {s.window}: {act[1]}", file=sys.stderr, flush=True)
                if act[1] == "Play Now":
                    since = self.since = now()   # this start's login: what the server says of the session from here on is of this one
                if act[0] == "type":
                    adb("shell", 'read -r text; input text "$text"', stdin=typed(act[1], self.name) + "\n")
                else:
                    adb("shell", "input", "tap", str(act[2]), str(act[3]))
                done.add(act[:2]); posted |= act[1] == FORM[2]
            time.sleep(1)
