"""Signs the app on a mobile in to its server and taps Play Now (stack/mobile.py). Seeded: before the app's first start its saved
sign-in (AppAuth's SharedPreferences AuthState) is written by run-as with Central's own tokens and game session. Browser: the start
signs in at Central's form. Each step acts once on the screen it reads (the host's GameStateChanged and LoginIndex lines, the focused
window, the view labels), then waits for the next; a screen it does not know, a refused login, a lost session or the app's death fails.
"""
import base64, datetime, hashlib, http.client, json, os, re, subprocess, sys, time, urllib.parse
from xml.sax.saxutils import escape

ADB = os.environ.get("ANDROID_SDK", "/mnt/c/Users/Alex/AppData/Local/Android/Sdk") + "/platform-tools/adb.exe"
PKG = "com.jagex.oldscape.android"
CANVAS = {0: ("Existing User", 1370, 625), 12: ("Accept", 1027, 668), 10: ("Play Now", 1197, 540)}   # LoginIndex: the button that leaves it, on the AVD's 2400x1080 landscape canvas
HOME = "com.android.settings"   # FallbackHome: the prepared AVD has no launcher (track.sh avd)
WAIT = {-1, 30, 37}   # no screen yet, the browser's sign-in, the connection to the world: the next screen comes from the app, the browser or the server
REFUSED = 9           # "Unexpected server response", Try again: a login response without a page of its own, or a failed reconnect after a lost connection
START_ERROR = 1000   # the app's start page "Error connecting to server": the host logs it as UNKNOWN (raw 1000), and nothing after it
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


def device(serial):
    """adb on that mobile: a call's output, asked again while WSL interop drops its stdio."""
    def adb(*a):
        while True:
            r = subprocess.run([ADB, "-s", serial, *a], capture_output=True, text=True, errors="replace", stdin=subprocess.DEVNULL)
            if "accept4 failed" not in r.stderr and "UtilAcceptVsock" not in r.stderr:
                return (r.stdout + (r.stderr if r.returncode else "")).replace("\r", "")
            time.sleep(1)
    return adb


def views(xml):
    """The window's labels {text: centre} and its text fields {hint: (text, focused, x, y)}."""
    nodes = [dict(re.findall(r'([\w-]+)="([^"]*)"', n)) for n in re.findall(r"<node ([^>]*)>", xml)]
    centre = lambda n: tuple((a + b) // 2 for a, b in zip(*[map(int, p) for p in re.findall(r"(\d+),(\d+)", n["bounds"])]))
    return ({n["text"].strip(): centre(n) for n in nodes if n.get("text", "").strip() and "bounds" in n},
            {n["hint"]: (n.get("text", ""), n.get("focused") == "true", *centre(n)) for n in nodes if n.get("class") == "android.widget.EditText" and n.get("hint")})


def labels(adb):
    adb("shell", "uiautomator", "dump", "/sdcard/ui.xml")
    return views(adb("exec-out", "cat", "/sdcard/ui.xml"))


def screen(adb):
    """(game state, LoginIndex, focused package, the labels of a window not the app's, the game's raw state, that window's text fields, Chrome's message removed by its timer)."""
    log = adb("logcat", "-d", "-s", "osrsrl-host:I", "cr_MessageQueueManager:W")
    st = re.findall(r"GameStateChanged (\w+)(?: \(raw (-?\d+))?", log); ix = re.findall(r"LoginIndex (\d+)", log)
    focus = re.search(r"mCurrentFocus=Window\{\S+ \S+ ([^/}\s]+)", adb("shell", "dumpsys", "window"))
    pkg = focus.group(1) if focus else ""
    lab, fields = ({}, {}) if pkg in (PKG, "") else labels(adb)
    return st[-1][0] if st else "", int(ix[-1]) if ix else -1, pkg, lab, int(st[-1][1]) if st and st[-1][1] else None, fields, bool(re.search(ASKED_OUT, log))


def form(lab, fields, name, posted, asked_out=False):
    """Central's form: each field tapped until focused, the name typed into it, both read back holding the name, then Sign in;
    after the post the form leaves, or Chrome asks to continue to the app (Continue); a validation tooltip, the form again with both fields empty (Central's 401)
    or Chrome's ask gone unanswered is FAILED naming it."""
    tip = next((t for t in lab if t.startswith("Please ")), None)   # Chrome's validation tooltip: the form did not post
    if tip:
        return ("fail", f"Central's form did not post: {tip}")
    if posted:   # the posted page stays drawn (its fields part cleared) until the redirect hands the app the code; Central's 401 is the same form, both fields empty
        if ASK in lab and any(t.startswith("Continue to ") for t in lab):
            return ("tap", f"Chrome's {ASK} to the app", *lab[ASK])
        if asked_out:
            return ("fail", "Chrome's message asking to continue to the app after Sign in went unanswered (removed by its timer): the redirect never reaches the app")
        empty = not any(fields.get(f, ("",))[0] for f in FORM[:2])
        return ("fail", f"Central answered its sign-in of {name} with its form again (401)") if empty else ("wait",)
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
        return ("type", f)   # empty, or the typed name still landing
    return ("tap", FORM[2], *lab[FORM[2]])


def step(st, ix, pkg, lab, raw=None, name="", fields=None, posted=False, asked_out=False, lost=False, browser=True):
    """The action on one screen: ('done',), ('wait',), ('tap', name, x, y), ('type', field) or ('fail', why).
    lost: the game server logged this start's session lost (the app may sit in LOADING after it with no end).
    browser False: the start is seeded signed in (seed), Play Now its one tap; a sign-in screen or the browser is FAILED."""
    if st == "LOGGED_IN":
        return ("done",)
    if lost:
        return ("fail", f"the game server lost {name}'s session while the app was {st}")
    if raw == START_ERROR:
        return ("fail", "the app's start error page 'Error connecting to server' (gameState 1000)")
    if not browser and (pkg == "com.android.chrome" or (st == "LOGIN_SCREEN" and ix in (0, 12))):
        return ("fail", f"the app asks to sign in ({pkg} LoginIndex {ix}): it did not take its seeded sign-in")
    if pkg == "com.android.chrome":
        err = next((t for t in lab if re.search(r"ERR_[A-Z_]+", t)), None)
        if err:
            return ("fail", f"the browser's sign-in: {err}")
        if all(l in lab for l in FORM):
            return form(lab, fields or {}, name, posted, asked_out)
        return ("wait",)   # the issuer's page redirects back to the app by itself (the prepared AVD's Chrome shows no first run or prompt)
    if pkg == "" or (pkg == HOME and st in ("", "UNKNOWN")) or (pkg == "com.android.systemui" and not lab):   # the system's own window with nothing on it: between two windows
        return ("wait",)   # no focused window, or the process runs before its window takes focus from the home: main() fails a death
    if pkg != PKG:
        return ("fail", f"an unknown window {pkg}: {', '.join(lab) or 'no labels'}")
    if st != "LOGIN_SCREEN":
        return ("wait",)   # starting, LOGGING_IN, LOADING: the next state comes from the app or the server
    if ix == REFUSED:
        return ("fail", "the server answered the login or its reconnect unexpectedly (LoginIndex 9)")
    if ix in CANVAS:
        return ("tap", *CANVAS[ix])
    return ("wait",) if ix in WAIT else ("fail", f"an unknown login screen (LoginIndex {ix})")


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
        """LOGGED_IN, or FAILED: why."""
        try:
            if not browser:
                self.seed()
        except (Refused, OSError) as e:
            return f"FAILED: {e}"
        adb, now = self.adb, lambda: datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
        adb("logcat", "-c")
        r = adb("shell", "am", "start", "-W", "-n", PKG + "/com.jagex.android.MainActivity")   # by component: the launcher filter has no DEFAULT category
        if "Status: ok" not in r and "Status: timeout" not in r:   # timeout: started, its first frame slower than -W waits
            return "FAILED: the app did not start: " + r.strip()
        acted, posted, since = None, False, None
        while True:
            st, ix, pkg, lab, raw, fields, asked_out = screen(adb)
            if adb("shell", f"pidof {PKG} || echo none").strip() == "none":
                return "FAILED: the app died"
            since = since or (st == "LOGGING_IN" and now())   # this start's login
            lost = bool(since) and st in ("LOGGING_IN", "LOADING") and self.lost(since)
            act = step(st, ix, pkg, lab, raw, self.name, fields, posted, asked_out, lost, browser)
            if act[0] == "done":
                return "LOGGED_IN"
            if act[0] == "fail":
                return "FAILED: " + act[1]
            here = (st, ix, pkg, act[:2])
            # one act a screen: a second tap toggles panels, a second typing doubles the name; a field alone is tapped until focused
            if act[0] in ("tap", "type") and (here != acted or act[1].endswith(" field")):
                print(f"{st} LoginIndex {ix} {pkg}: {act[1]}", file=sys.stderr, flush=True)
                adb("shell", "input", *(("text", self.name) if act[0] == "type" else ("tap", str(act[2]), str(act[3])))); acted = here
                posted |= act[1:2] == (FORM[2],)
            time.sleep(1)
