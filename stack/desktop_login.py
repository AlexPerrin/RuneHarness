#!/usr/bin/env python3
"""desktop_login.py <port> login|logout|state: drives a desktop's login screen through its devtools endpoint.

login: Play alone, the token login its Jagex session variables start; prints LOGGED_IN once the inventory widget shows
container 93, else FAILED: <reason>. logout: the client's window mode is put back to a new client's,
then the logout tab's button, again while the server keeps the player in (it does for some seconds after a hit): an
administrator's player leaves the fight first, by ::tele. At the login screen the chatbox it had is closed. It presses
keys and clicks nothing on the login screen: a
ban or lock page's top button opens runescape.com. <port> is as stack/desktop.py start printed it, <devtools port>-<key>: the
endpoint answers that key alone, whose digest is in DESKTOP_DIR/run/<devtools port - 7779>/guard, so a port that went to
another desktop is not acted on.
"""
import hashlib, json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mcp"))
import endpoint  # noqa: E402
RUN = f"{os.environ.get('DESKTOP_DIR', '/mnt/c/osrs-test')}/run"

LOGOUT_BUTTON = 11927560  # component.logout:logout
INVENTORY_ITEMS = 9764864  # component.inventory:items, one dynamic child per slot of container 93
FRAMES = 10  # state reads after Enter: the client takes a key on its next frame, the rest a margin on a loaded host
ASKS = 10  # times a player is asked to log out, READS state reads after each: a fight keeps them in for 16 game ticks after its last hit
READS = 5
AWAY = "::tele 3222 3218 0"  # Lumbridge, where nothing attacks: a boss that respawned hits for good a player who cannot die. A member's server ignores it
PLAY = "10"  # the login page of a Jagex session, Play its one key: the one a logout leaves
TICKS = 10  # game ticks a logged-in client waits for the inventory widget's slots: the server sends the interface and container 93 on the login tick


class Refused(Exception):
    """The endpoint answered with an error (an unknown key; get_client_state 'Cancelled' while the client starts)."""


class Cancelled(Refused):
    """The endpoint interrupted the call ('Cancelled': a caller's notifications/cancelled interrupts whichever call is active), or
    answered it unanswered past its bound (code -32002): it is there."""


def whole(f):  # f() again from its start while one of its calls is cancelled: a cancelled step may have half run (a type_chat half typed)
    while True:
        try:
            return f()
        except Cancelled:
            pass


class Halted(Exception):
    """The game client stopped on a fatal error (a JS5 refusal, CLIENT_OUT_OF_DATE): it prints error_game_<code> to its stdout, the instance's launch.log, and never logs in."""


def halted(port):  # the client's error_game_ line, None while it has printed none
    try:
        with open(f"{instance(port)}/launch.log", errors="replace") as f:
            return next((l.strip() for l in f if l.startswith("error_game_")), None)
    except OSError:
        return None


class Gone(Exception):
    """The desktop of that key is not on the port (stopped; another may be there)."""


def split(port):   # (the devtools port, the key); no key is nobody's
    number, _, key = str(port).partition("-")
    return int(number), key


def digest(key):
    return hashlib.sha256(key.encode()).hexdigest()


def instance(port):
    return f"{RUN}/{split(port)[0] - 7779}"


def read(port, name):  # a file of the instance on that devtools port, None when there is none
    try:
        with open(f"{instance(port)}/{name}") as f:
            return f.read()
    except OSError:
        return None


def there(port):   # whether the desktop on the port is the one of that key
    return (read(port, "guard") or "").strip() == digest(split(port)[1])


def ask(port, path="/mcp", body=None):
    """The endpoint's answer. Only the connect is bounded: once sent, a call waits for its answer. The endpoint runs its up's calls
    one at a time (DevtoolsOwner), so a call may queue behind a run's walk_to; a call given up on would still run later (a replayed ENTER)."""
    status, text = endpoint.ask(*split(port), path, body)
    if status == 401:
        raise Gone(f"no desktop {port}: {text}")
    if status != 200:
        raise Refused(f"{path}: {status} {text}")
    return text


def call(port, name, **args):
    asked = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}}).encode()
    while True:
        if not there(port):
            raise Gone(f"no desktop {port}: it was stopped, or never was")
        try:
            body = ask(port, body=asked)
            break
        except endpoint.Unreached as e:   # the request never reached the client
            if name == "get_client_state" or not isinstance(e.__cause__, TimeoutError):
                raise
            wait(port, (), leave=True)  # the client is busy starting: resend once it answers a state read again
    line = next((l[5:] for l in body.splitlines() if l.startswith("data:")), body)
    msg = json.loads(line); out = msg.get("result", {})
    text = "".join(c.get("text", "") for c in out.get("content", []) if c.get("type") == "text") or json.dumps(out)
    if "error" in msg or out.get("isError"):  # a refused call (an unknown key) must not pass as done
        unanswered = (msg.get("error") or {}).get("code") == -32002   # the endpoint's bound passed (a call ahead held the desktop, or the plugin hung): it is there
        raise (Cancelled if text == "Cancelled" or unanswered else Refused)(f"{name}: {msg.get('error') or text}")
    return text


def state(port):
    try:
        s = call(port, "get_client_state")
    except Refused:
        return {}  # no state yet (the client is starting, its thread busy): the next read has one
    except endpoint.Unreached as e:
        if isinstance(e.__cause__, TimeoutError):
            return {}
        raise
    try:
        s = json.loads(s)
    except ValueError:
        return {"gameState": s}
    return s


def wait(port, states, poll=2, leave=False):
    """Blocks until the game state is one of states (leave: is none of them); the client reports a state on every read,
    so nothing is timed."""
    while (g := (s := state(port)).get("gameState")) is None or (g in states) == leave:
        if e := halted(port):
            raise Halted(e)
        time.sleep(poll)
    return s


def attempt(port):
    """Presses Enter and returns the attempt's end state: LOGGED_IN or LOGIN_SCREEN, or None when the key started no attempt.
    The client takes a key on its next frame and a submit leaves LOGIN_SCREEN on that frame, and each state read runs on a
    frame, so FRAMES reads still on LOGIN_SCREEN are a page Enter does not submit (a refusal's response page). Nothing clicks
    these pages: the top button of a ban or lock page opens runescape.com in the user's browser."""
    call(port, "press_key", key="ENTER")
    for _ in range(FRAMES):
        if state(port).get("gameState") != "LOGIN_SCREEN":
            return wait(port, ("LOGGED_IN", "LOGIN_SCREEN"))["gameState"]
    return None


def token(port):
    s = wait(port, ("LOGIN_SCREEN", "LOGGED_IN"))
    if s["gameState"] == "LOGGED_IN":
        return inventory(port)
    if number(port) != PLAY:   # a notice left by how the last session ended, as a connection lost: Enter closes it where it submits nothing
        call(port, "press_key", key="ENTER")
        if all(number(port) != PLAY for _ in range(FRAMES)):
            return f"FAILED: Enter does not close login page {page(port)}"
    return result(port, attempt(port), "the server refused the token")   # the session's login page, Play its one key (the launcher's preferences hold the terms accepted): the client fetches its token from param 11


def result(port, g, refused):
    if g == "LOGGED_IN":
        return inventory(port)
    return f"FAILED: {'Enter started no login' if g is None else f'back at the login screen: {refused}'}: login page {page(port)}"


def page(port):
    """The login page's number in the client and what it reads."""
    return " | ".join(ask(port, "/login/page").splitlines())


def number(port):
    return page(port).split(" | ")[0]


def inventory(port):
    """LOGGED_IN when the inventory widget's slots show container 93's items, else FAILED naming both (an empty widget over
    a full container leaves every item_action unfound); waits until the logged-in client has built the widget's slots, and
    FAILED once TICKS game ticks pass without them (the server sent no inventory)."""
    base = first = None
    while True:
        try:
            slots = json.loads(call(port, "get_widget", componentId=INVENTORY_ITEMS)).get("dynamicChildren") or []
        except Refused:  # not built yet: the interface opens after LOGGED_IN
            slots = []
        if slots:
            break
        if (t := tick(port)) is not None:
            base = t if base is None else base   # the newest event may be from an earlier login (the tick goes on across logins): count from the first one after it
            first = t if first is None and t != base else first
            if first is not None and t - first >= TICKS:
                return f"FAILED: {TICKS} game ticks after LOGGED_IN the inventory widget has no slots: the server sent no inventory (container 93)"
        time.sleep(1)
    shown = {c["childIndex"]: (c["itemId"], c["itemQuantity"]) for c in slots if not c.get("selfHidden") and c.get("itemId", -1) > 0}
    try:
        held = {i["slot"]: (i["itemId"], i["quantity"]) for i in json.loads(call(port, "get_inventory", inventoryId=93))["items"]}
    except Refused:  # no container 93: the server sent no inventory, an empty one
        held = {}
    return "LOGGED_IN" if shown == held else f"FAILED: the inventory widget shows {shown} but container 93 holds {held}"


def state_line(port):
    """(0, the client's state) or (1, FAILED: why) when the endpoint or its client thread is gone (a crash, a probe
    that stopped the client); a busy client (Cancelled) is there."""
    try:
        return 0, call(port, "get_client_state")
    except Cancelled as e:
        return 0, str(e)
    except (OSError, Refused, Gone) as e:
        return 1, f"FAILED: devtools endpoint on {port}: {e}"


def tick(port):  # the game tick of the newest recorded event (a logged-in client's interfaces fire scripts every frame), None before any
    events = json.loads(call(port, "get_timeline", channels=["script", "var", "chat", "container"], limit=1)).get("events") or []
    return events[-1]["tick"] if events else None


def relog(port):
    """Out by the button and in again to the same character, where it stands: '' or why not."""
    got = act(port, "leave")
    got = act(port, "login") if got == "LOGIN_SCREEN" else got
    return "" if got == "LOGGED_IN" else got


def logout(port, away=True):
    got = out(port, away)
    if got == "LOGIN_SCREEN":
        ask(port, "/chatbox/closed")   # else its scripts send the next character's login a chat filter of their own (DevtoolsOwner.java)
    return got


def out(port, away=True):
    """away: a player the server keeps in is moved out of the fight; else it is asked again until the fight lets it go."""
    if state(port).get("gameState") == "LOGIN_SCREEN":
        return "LOGIN_SCREEN"
    ask(port, "/window/fixed")   # a new client's window mode, which its next login tells the server (DevtoolsOwner.java)
    for _ in range(ASKS):
        call(port, "invoke_menu_action", param0=-1, param1=LOGOUT_BUTTON, type="CC_OP", identifier=1, option="Logout")
        for _ in range(READS):
            time.sleep(1)
            if state(port).get("gameState") not in ("LOGGED_IN", None):
                return wait(port, ("LOGIN_SCREEN",))["gameState"]
        if away:
            call(port, "type_chat", text=AWAY)
            call(port, "wait_for", condition="ticks", value=2)   # the client takes no tick while it loads the map there: logged out before it has, it is back in a game with no server once it did, and says so 15 s later on a page of its own
    return f"FAILED: the server kept the player in, asked {ASKS} times to log out"


def seen(port, first=None):
    """What a logged-in client shows that its account does not decide alone: the window mode (its own setting, by which the server
    picks the gameframe), where the camera is told to point (where it rests is the terrain's, and one off by how it came there), the interfaces drawn, and the
    player's tile; once two reads agree, or one is `first`."""
    def rest():
        was = None
        while True:
            call(port, "wait_for", condition="ticks", value=3)
            s = state(port)
            now = {k: s.get(k) for k in ("resized", "canvasWidth", "canvasHeight", "cameraZoom", "worldX", "worldY", "plane", "menuOpen")} | {
                "camera": json.loads(call(port, "set_camera")), "interfaces": sorted(json.loads(call(port, "list_interfaces"))["visibleInterfaceIds"])}
            if now in (was, first):
                return now
            was = now
    return whole(rest)


def act(port, what):
    """The action's last word: LOGGED_IN, LOGIN_SCREEN, or FAILED: why."""
    try:
        return whole(lambda: token(port) if what == "login" else logout(port, what != "leave"))
    except (OSError, Refused, Gone) as e:
        return f"FAILED: devtools endpoint on {port}: {e}"
    except Halted as e:
        return f"FAILED: the client stopped: {e}"


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[2] not in ("login", "logout", "state"):
        print(__doc__); sys.exit(2)
    if sys.argv[2] == "state":
        rc, text = state_line(sys.argv[1]); print(text); sys.exit(rc)
    r = act(*sys.argv[1:]); print(r)
    sys.exit(0 if r in ("LOGGED_IN", "LOGIN_SCREEN") else 1)
