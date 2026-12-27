"""Signs the app on a mobile in to its server and taps Play Now (stack/mobile.py). Seeded: before the app's first start its saved
sign-in (AppAuth's SharedPreferences AuthState) is written by run-as with Central's own tokens and game session. Browser: the start
signs in at Central's form. Each step acts once on the screen it reads (the host's GameStateChanged and LoginIndex lines, the focused
window, the view labels), then waits for the next. A wait is a named state something else ends: the app, Chrome or the server. A refused
login, a lost session or the app's death fails; a screen it cannot name, or one that did not take its tap or text, is Unknown, with the
activity in front.
"""
import base64, collections, datetime, hashlib, http.client, json, os, re, subprocess, sys, time, urllib.parse
from xml.sax.saxutils import escape

from server import Failed

ADB = os.environ.get("ANDROID_SDK", "/mnt/c/Users/Alex/AppData/Local/Android/Sdk") + "/platform-tools/adb.exe"
PKG = "com.jagex.oldscape.android"
CANVAS = {0: ("Existing User", 1370, 625), 12: ("Accept", 1027, 668), 10: ("Play Now", 1197, 540)}   # LoginIndex: the button that leaves it, on the AVD's 2400x1080 landscape canvas
HOME = "com.android.settings"   # FallbackHome: the prepared AVD has no launcher (track.sh avd)
WAIT = {-1, 30, 37}   # no screen yet, the browser's sign-in, the connection to the world: the next screen comes from the app, the browser or the server
STATES = {("", None), ("UNKNOWN", 1), ("UNKNOWN", 2), ("UNKNOWN", 5), ("LOGGING_IN", 20), ("LOADING", 25), ("CONNECTION_LOST", 40)}   # the app starts, logs in or reconnects: it logs the next
ACTIVITIES = (PKG + "/com.jagex.android.MainActivity", PKG + "/net.openid.appauth.")   # the game; AppAuth's, which open the browser and take its redirect
TAB = "com.android.chrome/org.chromium.chrome.browser.customtabs.CustomTabActivity"   # where AppAuth's browser sign-in is drawn
MARK = "hd-login"   # the log's first line of a start: while the log holds it, it holds every line of the app since
REFUSED = 9           # "Unexpected server response", Try again: a login response without a page of its own, or a failed reconnect after a lost connection
START_ERROR = 1000   # the app's start page "Error connecting to server": the host logs it as UNKNOWN (raw 1000), and nothing after it
STATE = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "get_client_state", "arguments": {}}})
BUSY = "Timed out waiting for the client thread"   # the devtools' answer while one cycle of the game takes over 5 s
FORM = ("Username", "Password", "Sign in")   # Central's sign-in form (no dev account): each mobile its slug's own account, never one shared (a second login of one account is refused Duplicate)
# Chrome's message before it opens the app for a redirect it no longer counts as the user's (the post's answer came more than 15 s after
# the tap): "Continue to Old School RuneScape?" with its button Continue, removed unanswered after 10 s (logcat: reason 3, its timer)
ASK, ASKED_OUT = "Continue", "cr_MessageQueueManager: Removed message with ID \\d+ and key \\S+ from queue because of reason 3"


CLIENT, REDIRECT = "com_jagex_auth_mobile_android_osrs", "com.jagex.mobilesdk.android.osrs:/oauth2redirect"   # the app's AppAuth client (logcat's Authorization Request)


def central(port, path, body, **headers):
    """(status, Location, body) of a POST to the server's Central, its redirect not followed (the app's redirect URI is no http one)."""
    c = http.client.HTTPConnection("127.0.0.1", int(port), timeout=30)
    c.request("POST", path, body, {"Content-Type": "application/x-www-form-urlencoded", **headers})
    r = c.getresponse(); out = r.status, r.getheader("Location", ""), r.read(); c.close()
    return out


def auth_state(port, name):
    """The app's saved sign-in of `name` (ta.m: SharedPreferences AuthState, key state): Central's form post, code, tokens and game session, as the app's sign-in makes them."""
    form = lambda **f: urllib.parse.urlencode(f).encode()
    st, loc, _ = central(port, "/oauth2/auth", form(username=name, password=name, redirect_uri=REDIRECT, client_id=CLIENT, state="up"))   # its first sign-in registers the account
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
# shown: the labels of a window not the app's {text: centre}, without Chrome's toolbar; fields: its text fields. asked_out: Chrome's message
# removed by its timer. whole: the log still holds the start's first line.
Screen = collections.namedtuple("Screen", "state raw index window front shown fields asked_out whole", defaults=("", None, -1, "", "", {}, {}, False, True))


def device(serial):
    """adb on that mobile: a call's output, asked again while WSL interop drops its stdio."""
    def adb(*a):
        while True:
            r = subprocess.run([ADB, "-s", serial, *a], capture_output=True, text=True, errors="replace", stdin=subprocess.DEVNULL)
            if "accept4 failed" not in r.stderr and "UtilAcceptVsock" not in r.stderr:
                return (r.stdout + (r.stderr if r.returncode else "")).replace("\r", "")
            time.sleep(1)
    return adb


def cycled(adb):
    """Whether the game ran a whole cycle since the call: True, None while it is busy in one, False when its devtools do not answer. The
    devtools answer at the end of a cycle, after the host logged its page: the first answer's cycle may have begun before the call, the second's did not."""
    auth = re.findall(r"httpserver token (\w+) port (\d+)", adb("logcat", "-d", "-s", "osrsrl-host:I"))
    if not auth:
        return False
    token, port = auth[-1]
    head = "\\r\\n".join(("POST /mcp HTTP/1.1", f"Host: 127.0.0.1:{port}", "Content-Type: application/json", "Accept: application/json, text/event-stream",
                          f"Authorization: Bearer {token}", f"Content-Length: {len(STATE)}", "Connection: close", "", ""))
    call = f"printf '{head}%s' '{STATE}' | nc 127.0.0.1 {port}"
    said = adb("shell", f"{call}; {call}")
    return True if said.count("gameState") == 2 else None if BUSY in said else False


def views(xml):
    """The window's labels {text: centre}, without Chrome's address bar and the page's title, and its text fields {hint: (text, focused, x, y)}."""
    nodes = [dict(re.findall(r'([\w-]+)="([^"]*)"', n)) for n in re.findall(r"<node ([^>]*)>", xml)]
    centre = lambda n: tuple((a + b) // 2 for a, b in zip(*[map(int, p) for p in re.findall(r"(\d+),(\d+)", n["bounds"])]))
    label = lambda n: (n.get("text", "").strip() and "bounds" in n and n.get("class") not in ("android.widget.EditText", "android.webkit.WebView")
                       and n.get("resource-id") != "com.android.chrome:id/url_bar")
    return ({n["text"].strip(): centre(n) for n in nodes if label(n)},
            {n["hint"]: (n.get("text", ""), n.get("focused") == "true", *centre(n)) for n in nodes if n.get("class") == "android.widget.EditText" and n.get("hint")})


def labels(adb):
    adb("shell", "rm -f /sdcard/ui.xml; uiautomator dump /sdcard/ui.xml")   # a dump that fails leaves none, not the last screen's
    return views(adb("exec-out", "cat", "/sdcard/ui.xml"))


def screen(adb, pids):
    """What the mobile shows, the app's lines those of its running process."""
    log = adb("logcat", "-d", "-v", "threadtime", "-s", "osrsrl-host:I", "cr_MessageQueueManager:W", MARK + ":I")
    said = "\n".join(l for l in log.splitlines() if l.split()[2:3] and l.split()[2] in pids)
    st = re.findall(r"GameStateChanged (\w+)(?: \(raw (-?\d+))?", said); ix = re.findall(r"LoginIndex (\d+)", said)
    windows = adb("shell", "dumpsys", "window")
    window = re.search(r"mCurrentFocus=Window\{\S+ \S+ ([^}]*)\}", windows); front = re.search(r"mFocusedApp=ActivityRecord\{\S+ \S+ (\S+)", windows)
    window, front = window[1] if window else "", front[1] if front else ""
    pkg, _, name = front.partition("/")
    return Screen(st[-1][0] if st else "", int(st[-1][1]) if st and st[-1][1] else None, int(ix[-1]) if ix else -1, window, f"{pkg}/{pkg}{name}" if name.startswith(".") else front,
                  *(({}, {}) if window.startswith(PKG + "/") or not window else labels(adb)), bool(re.search(ASKED_OUT, log)), MARK in log)


def form(lab, fields, name, posted, asked_out=False):
    """Central's form: each field tapped, the name typed into it, both read back holding the name, then Sign in;
    after the post the form leaves, or Chrome asks to continue to the app (Continue); a validation tooltip, the form again with both fields empty (Central's 401)
    or Chrome's ask gone unanswered is FAILED naming it. A page that took the tap on Sign in moved the focus from Password to it, before the post is answered."""
    tip = next((t for t in lab if t.startswith("Please ")), None)   # Chrome's validation tooltip: the form did not post
    if tip:
        return ("fail", f"Central's form did not post: {tip}")
    if posted:   # the posted page stays drawn (its fields part cleared) until the redirect hands the app the code; Central's 401 is the same form, both fields empty
        if ASK in lab and any(t.startswith("Continue to ") for t in lab):
            return ("tap", f"Chrome's {ASK} to the app", *lab[ASK])
        if asked_out:
            return ("fail", "Chrome's message asking to continue to the app after Sign in went unanswered (removed by its timer): the redirect never reaches the app")
        if not any(fields.get(f, ("",))[0] for f in FORM[:2]):
            return ("fail", f"Central answered its sign-in of {name} with its form again (401)")
        return ("unknown", f"the page did not take the tap on {FORM[2]}") if fields.get(FORM[1], ("", False))[1] else ("wait",)
    for f in FORM[:2]:
        if f not in fields:
            return ("fail", f"Central's form has no {f} field: {', '.join(lab)}")
        text, focused, x, y = fields[f]
        if text == name:
            continue
        if not focused:
            return ("tap", f"{f} field", x, y)
        if text and not name.startswith(text):
            return ("fail", f"Central's {f} field holds {text!r}, not {name}")
        return ("type", f)
    return ("tap", FORM[2], *lab[FORM[2]])


def step(s, name="", posted=False, lost=False, browser=True):
    """The action on one screen: ('done',), ('wait',), ('tap', name, x, y), ('type', field), ('fail', why) or ('unknown', why).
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
    pkg = s.window.partition("/")[0]
    if pkg in ("", HOME) or (pkg == "com.android.systemui" or s.window == "NotificationShade") and not s.shown:
        # between two windows: the system gives the focus to the activity it already made the focused app, the app's or Chrome's
        return ("wait",) if not s.front or s.front == TAB or s.front.startswith(ACTIVITIES) else ("unknown", "neither the app nor its sign-in is in front")
    if not s.window.startswith(ACTIVITIES):
        return ("unknown", "a window that is no part of the sign-in")
    if s.state != "LOGIN_SCREEN":
        return ("wait",) if (s.state, s.raw) in STATES else ("unknown", "a game state that is no part of the sign-in")
    if s.index == REFUSED:
        return ("fail", "the server answered the login or its reconnect unexpectedly (LoginIndex 9)")
    if s.index in CANVAS:
        return ("tap", *CANVAS[s.index])
    return ("wait",) if s.index in WAIT else ("unknown", "a login screen that is no part of the sign-in")


def chrome(s, name, posted):
    """Chrome's tab: Central's form, or a page still empty, which Chrome ends with the form or its own ERR_ page."""
    if err := next((t for t in s.shown if re.search(r"ERR_[A-Z_]+", t)), None):
        return ("fail", f"the browser's sign-in: {err}")
    tip = any(t.startswith("Please ") for t in s.shown)
    if all(l in s.shown for l in FORM) and (posted or tip or set(s.shown) == set(FORM)):
        return form(s.shown, s.fields, name, posted, s.asked_out)
    return ("unknown", "a page or a prompt that is not Central's form alone") if s.shown else ("wait",)


class Login:
    def __init__(self, adb, server_name, port, container):
        self.adb, self.port, self.container = adb, port, container
        self.name = f"h{int(hashlib.sha1(server_name.encode()).hexdigest(), 16) % 10**9:09d}m"   # a login name takes 12; digits only, as stack/desktop.py's

    def lost(self, since):
        """The game server logged the account's session lost since then (UTC ISO)."""
        r = subprocess.run(["docker", "logs", "--since", since + "Z", self.container], capture_output=True, text=True, errors="replace")
        return f"Game session lost: user='{self.name}'" in r.stdout + r.stderr

    def left(self, since):
        """The game server logged the account out since then: until it has, its next login is refused Duplicate."""
        r = subprocess.run(["docker", "logs", "--since", since + "Z", self.container], capture_output=True, text=True, errors="replace")
        return f"Logout: player={self.name}" in r.stdout + r.stderr

    def seed(self):
        xml = auth_state(self.port, self.name)
        self.adb("shell", f"run-as {PKG} sh -c 'mkdir -p shared_prefs && echo {base64.b64encode(xml.encode()).decode()} | base64 -d > shared_prefs/AuthState.xml'")
        if self.adb("shell", f"run-as {PKG} cat shared_prefs/AuthState.xml") == xml:
            return
        # a release is not debuggable, so run-as is refused: where adbd runs as root (a sampled start), written as the app's own file
        d, b64 = f"/data/data/{PKG}", base64.b64encode(xml.encode()).decode()
        self.adb("shell", f"mkdir -p {d}/shared_prefs && echo {b64} | base64 -d > {d}/shared_prefs/AuthState.xml && chown -R $(stat -c %u:%g {d}) {d}/shared_prefs && restorecon -R {d}/shared_prefs")
        if self.adb("shell", f"cat {d}/shared_prefs/AuthState.xml") != xml:
            raise Refused("neither run-as nor root wrote the app's saved sign-in")

    def run(self, browser=False):
        """LOGGED_IN, or FAILED: why; Unknown on a screen it cannot name."""
        adb, now = self.adb, lambda: datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
        # the log is emptied and marked before the app is stopped: whatever starts the app again, its process is younger than the mark
        adb("logcat", "-G", "16M")
        adb("logcat", "-c")
        adb("shell", "log", "-t", MARK, "start")
        adb("shell", "am", "force-stop", PKG)
        try:
            if browser:   # Chrome reads its command line from here as the debug app alone: a new profile opens on Central's form, not its first run
                adb("shell", "echo 'chrome --disable-fre --no-first-run --no-default-browser-check' > /data/local/tmp/chrome-command-line; am set-debug-app --persistent com.android.chrome")
            else:
                self.seed()
        except (Refused, OSError) as e:
            return f"FAILED: {e}"
        r = adb("shell", "am", "start", "-W", "-n", PKG + "/com.jagex.android.MainActivity")   # by component: the launcher filter has no DEFAULT category
        if "Status: ok" not in r and "Status: timeout" not in r:   # timeout: started, its first frame slower than -W waits
            return "FAILED: the app did not start: " + r.strip()
        done, cycle, posted, since, ran = set(), None, False, None, False   # done: the acts of this start. cycle: what cycled said since the last
        while True:
            pids = adb("shell", f"pidof {PKG} || echo none").split()
            if pids == ["none"]:
                # none yet: right after an update the system holds the app's activity in front and starts its process later; without that activity it is gone
                if ran or not screen(adb, pids).front.startswith(ACTIVITIES):
                    return "FAILED: the app died"
                time.sleep(1)
                continue
            if not pids or not all(p.isdigit() for p in pids):
                return "FAILED: the mobile does not answer: " + " ".join(pids)
            ran, s = True, screen(adb, pids)
            lost = bool(since) and s.state in ("LOGGING_IN", "LOADING") and self.lost(since)
            act = step(s, self.name, posted, lost, browser)
            if act[:2] in done:   # one act a start: a second tap toggles panels, a second typing doubles the name
                # input returned once the window had handled the event. Chrome's dump is of its page gone idle since; the game's page is read again
                # after a whole cycle since. A screen that then asks for the same act did not take it, or came back to where it was
                if cycle is None and s.window != TAB:
                    cycle = cycled(adb)
                    continue
                text = s.fields.get(act[1], ("",))[0]
                act = ("unknown", (f"{act[1]} holds {text!r} after {self.name} was typed" if act[0] == "type" else f"it asks again for the tap on {act[1]}")
                       + (", and the game's devtools do not say that it ran on since" if cycle is False else ""))
            if act[0] == "done":
                return "LOGGED_IN"
            if act[0] == "fail":
                return "FAILED: " + act[1]
            if act[0] == "unknown":
                raise Unknown(f"the sign-in cannot go on from its screen: {s.window or s.front or 'no window'} in front (activity {s.front or 'none'}), the app {s.state or 'silent'}"
                              f"{'' if s.raw is None else f' (raw {s.raw})'} LoginIndex {s.index}: {act[1]}{': ' * bool(s.shown)}{', '.join(s.shown)}")
            if act[0] in ("tap", "type"):
                print(f"{s.state} LoginIndex {s.index} {s.window}: {act[1]}", file=sys.stderr, flush=True)
                if act[1] == "Play Now":
                    since = now()   # this start's login: what the server says of the session from here on is of this one
                adb("shell", "input", *(("text", self.name) if act[0] == "type" else ("tap", str(act[2]), str(act[3]))))
                done.add(act[:2]); posted |= act[1] == FORM[2]; cycle = None
            time.sleep(1)
