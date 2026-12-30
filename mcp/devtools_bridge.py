#!/usr/bin/env python3
"""MCP stdio front for the devtools bridges, so a session connects whether or not a client is running.

  mcp/devtools_bridge.py <name> <backend> [args...]   (a backend http://127.0.0.1:<port>/mcp is POSTed to directly)

`initialize` is answered here; `tools/list` and every other request run `<backend> --call <method> <params>` one at a
time (the Android bridge takes it, its `ANDROID_SERIAL` a call's
`serial` argument: one bridge serves every run's mobile, so a call naming none is refused; `tools/list` uses any up's
mobile where it names none), or are POSTed to the desktop client's devtools endpoint (the bring-up's ports 7780+, `tools/list` naming none to the last that logged in;
a tool's `port` argument names the client, <port>-<key> as its start printed it, and a call naming none is refused: one bridge
serves every run; the endpoint answers that key alone, and the bridge knows none by itself), so a client started after the session is used
on its next call. Desktop requests run each in its own thread: one session's runs share this process, and a call
answers as soon as its client does, never queued behind another run's long walk_to or wait_for.
A desktop walk_to walks to its tile at any distance in minimap clicks of at most STEP tiles (walk below).
A live tools list is cached in ~/.cache/osrs-devtools/tools-<name>.json; without a live client the cache, else
mcp/devtools-snapshot.json, answers it. One asked of a client by name is that client's own or an error, and is not cached. A call with no client returns the backend's error, not a dead server.
A desktop call's answer names a dropped session (the client back at the login screen) after its own content.
Every request with an id is answered: a desktop call is bounded whole (its connect, then ANSWER_WAIT past what its own
arguments let it wait), and an exception is an error.
"""
import glob
import json
import math
import os
import re
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import endpoint  # noqa: E402
STACKS = os.path.join(os.path.dirname(HERE), "state", "stack")
SNAPSHOT = json.load(open(os.path.join(HERE, "devtools-snapshot.json")))
DESKTOPS = os.path.join(os.environ.get("DESKTOP_DIR", "/mnt/c/osrs-test"), "run")
OUT = threading.Lock()


def reply(msg_id, **body):
    with OUT:
        print(json.dumps({"jsonrpc": "2.0", "id": msg_id, **body}, separators=(",", ":")), flush=True)


ANSWER_WAIT = 30   # seconds past a call's own timeoutMs a desktop has to answer it: the plugin bounds its client-thread and frame waits at 5 s each
STEP_WAIT = 5   # seconds a step of a run_batch has beside its own timeoutMs: the plugin's bound on its client thread
WAIT_FOR = 10_000   # the timeoutMs of a wait_for that names none, as the plugin has it


def waits(tool, args):
    """Seconds a tool may take by its own arguments: its timeoutMs, and of a run_batch what its steps may take one after another."""
    if tool == "run_batch":
        return sum(STEP_WAIT + waits(s.get("tool"), s.get("arguments") or {}) for s in args.get("steps") or ())
    return (args.get("timeoutMs") or (WAIT_FOR if tool == "wait_for" else 0)) / 1000


def post(url, method, params):
    """The desktop devtools endpoint's JSON-RPC reply (JSON or SSE framed); the tool's `port` argument picks the client."""
    port, _, key = str((params.get("arguments") or {}).pop("port", "")).partition("-")
    port = int(port or re.search(r":(\d+)/", url)[1])
    limit = ANSWER_WAIT + waits(params.get("name"), params.get("arguments") or {})
    out = []
    def fetch():
        try:
            out.append(endpoint.ask(port, key, body=json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode(), within=limit)[1])
        except OSError as e:
            out.append(e)
    # the whole call is bounded, not each socket read (a body read is many): a hung client answers no call past it
    t = threading.Thread(target=fetch, daemon=True)
    t.start()
    t.join(endpoint.CONNECT + limit)
    if not out or isinstance(out[0], TimeoutError):
        return {"error": {"code": -32000, "message": f"the desktop client on port {port} took the call and did not answer within {limit:g} s: it is hung (stack/desktop.py stop and start <name>)"}}
    if isinstance(out[0], endpoint.Unreached):
        return {"error": {"code": -32000, "message": f"no desktop client listens on port {port}, the call reached none ({out[0]}; stack/desktop.py start <name> starts one)"}}
    if isinstance(out[0], OSError):
        return {"error": {"code": -32000, "message": f"the desktop client on port {port} ended during the call ({out[0]})"}}
    body = out[0]
    return json.loads(next((l[5:] for l in reversed(body.splitlines()) if l.startswith("data:")), body))


def backend(cmd, method, params):
    """The backend's JSON-RPC reply to one request, a tool's bare answer (the plugin's list_friends and list_ignore) wrapped
    as the MCP result every other tool answers: a session shows nothing of a result without `content`."""
    r = request(cmd, method, params)
    if method == "tools/call" and "result" in r and not (isinstance(r["result"], dict) and "content" in r["result"]):
        r["result"] = {"content": [{"type": "text", "text": json.dumps(r["result"], separators=(",", ":"))}]}
    return r


def request(cmd, method, params):
    """The client's own reply to one request, or an error when it printed none."""
    if cmd[0].startswith("http"):
        return post(cmd[0], method, params)
    serial = (params.get("arguments") or {}).pop("serial", None) or next(iter(mobiles()), "")
    p = subprocess.run([*cmd, "--call", method, json.dumps(params)], capture_output=True, text=True, timeout=240,
                       env={**os.environ, "ANDROID_SERIAL": serial})
    for line in reversed(p.stdout.splitlines()):
        if line.startswith("{"):
            return json.loads(line)
    sys.stderr.write(p.stderr[-400:])
    return {"error": {"code": -32000, "message": (p.stderr.strip() or "no reply from the client bridge")[-300:]}}


BUSY = "Timed out waiting for the client thread"   # the plugin's answer when the client's frame took over 5 s, as while it loads a map region
LOOKS = 12   # times a busy client is asked again before it counts as hung
READ = re.compile(r"get_|list_|wait_for$|observe$|find_path$|is_walkable$")   # tools that change nothing, so asking twice is asking once


def patient(cmd, method, params):
    """backend, asked again while the client is only busy. For what is safe to do twice: a read, a walk's click."""
    for _ in range(LOOKS):
        r = backend(cmd, method, {**params, "arguments": dict(params.get("arguments") or {})})
        if BUSY not in json.dumps(r.get("result") or ""):
            break
    return r


def mobiles():
    """The serials of the ups' mobiles, each in its directory (stack/mobile.py): mobile, or mobile-<who> when started as one."""
    up = []
    for f in sorted(glob.glob(os.path.join(STACKS, "*", "mobile*", "serial"))):
        try:
            with open(f) as serial:
                up.append(serial.read().strip())
        except FileNotFoundError:   # stopped since it was listed
            continue
    return [s for s in up if s]


def desktop_up():
    """The port of the desktop that logged in last, whoever's (stack/desktop.py), '' with none: what tools there are is no run's, and asks no key."""
    up = []
    for f in glob.glob(os.path.join(DESKTOPS, "*", "first")):
        if not (n := os.path.basename(os.path.dirname(f))).isdecimal():   # another name is no desktop's
            continue
        try:
            up.append((os.path.getmtime(f), 7779 + int(n)))
        except FileNotFoundError:   # stopped since it was listed
            continue
    return str(max(up)[1]) if up else ""


STEP = 12   # tiles per click: inside the minimap circle (48 px from its centre) clear of its orbs
TOPLEVELS = (161, 164, 548)   # resizable classic, resizable modern, fixed: the interface holding the minimap


def text(r):
    """The JSON a devtools tool result carries; its error raised."""
    if "result" not in r or r["result"].get("isError"):
        raise RuntimeError(json.dumps(r.get("result") or r.get("error")))
    t = r["result"]["content"][0]["text"]
    return json.loads(t) if t[:1] in "{[" else t


def minimap(call):
    """The centre of the minimap's draw area: the visible component of content type 1338 (the client draws the map in it)."""
    for i in TOPLEVELS:
        try:
            cs = text(call("dump_interface", {"interfaceId": i}))["components"]
        except RuntimeError:
            continue
        for c in cs:
            if c.get("contentType") == 1338 and not c.get("hidden"):
                b = c["bounds"]
                return b["x"] + b["width"] // 2, b["y"] + b["height"] // 2
    raise RuntimeError("no minimap on screen")


LEG = 60   # seconds a click has to move the player, and again for the player to stand


def until(seen):
    """Whether seen() held within LEG. A walk reads and never calls wait_for: one that ends moves on what the caller's next wait counts from."""
    end = time.monotonic() + LEG
    while not (held := seen()) and time.monotonic() < end:
        time.sleep(.1)
    return held


def walk(cmd, params):
    """walk_to over any distance: clicks on the minimap of at most STEP tiles toward the tile, each until the player has
    moved closer to the clicked tile and is idle again. The client's own walk_to clicks the viewport, where a far tile lies
    under the chatbox or the side panels, or a minimap point the client cannot find; a minimap click reaches every direction.
    The walk is one action: each click but the first says that it continues it, so the caller's next wait counts from the first."""
    a = params.get("arguments") or {}
    port = {"port": a["port"]} if "port" in a else {}
    call = lambda tool, args: patient(cmd, "tools/call", {"name": tool, "arguments": {**args, **port}})
    x, y, stuck, seen = a["x"], a["y"], False, []
    try:
        cx, cy = minimap(call)
        while True:
            st = text(call("get_client_state", {}))
            px, py = st["worldX"], st["worldY"]
            d = max(abs(x - px), abs(y - py))
            stuck = stuck or (px, py) in seen   # back on a tile the walk clicked from: going round in circles
            seen.append((px, py))
            if d == 0 or stuck:
                break
            k = min(1, STEP / d)
            sx, sy = px + round((x - px) * k), py + round((y - py) * k)
            # the tile's offset on the minimap: 4 px a tile (shortcut: the default minimap zoom; read the client's zoom
            # once a session changes it), turned by the camera yaw as the client turns the map (2048 units a turn)
            t = (st.get("cameraYaw") or 0) * math.pi / 1024
            dx, dy = (sx - px) * 4, (sy - py) * 4
            text(call("click", {"x": round(cx + dx * math.cos(t) + dy * math.sin(t)), "y": round(cy - (dy * math.cos(t) - dx * math.sin(t))),
                                **({"continues": True} if len(seen) > 1 else {})}))
            sd = max(abs(sx - px), abs(sy - py))
            def closer():
                at = text(call("get_client_state", {}))
                return "worldX" in at and max(abs(sx - at["worldX"]), abs(sy - at["worldY"])) < sd

            def idle():
                at = text(call("get_combat_state", {}))
                return at["loggedIn"] and not at["moving"] and not at["animating"]
            stuck = not until(closer)
            if not stuck:
                until(idle)
    except RuntimeError as e:
        return {"result": {"content": [{"type": "text", "text": f"walk_to {x},{y}: {e}"}], "isError": True}}
    msg = f"walk_to {x},{y}: at {px},{py}, {d} tiles away; clicked from " + " ".join(f"{p[0]},{p[1]}" for p in seen[:-1]) + (" (stuck: no closer, or back where it clicked before)" if stuck else "")
    return {"result": {"content": [{"type": "text", "text": msg}], **({"isError": True} if stuck else {})}}


DROPPED = ("LOGIN_SCREEN", "LOGIN_SCREEN_AUTHENTICATOR", "CONNECTION_LOST")


def session(cmd, port, r):
    """A desktop call's result, flagged when the session behind it has dropped (the server's idle logout, a disconnect):
    an empty answer from a logged-out client reads like an empty scene."""
    try:
        g = text(backend(cmd, "tools/call", {"name": "get_client_state", "arguments": dict(port)})).get("gameState")
    except (RuntimeError, AttributeError):
        return r
    if g not in DROPPED:
        return r
    note = {"type": "text", "text": f"desktop {port['port']} is at {g}: its session dropped; log it in again "
            "(stack/desktop_login.py <port> login)"}
    return {"result": {**r["result"], "content": [*r["result"].get("content", []), note]}}


def tools(name, cmd, where):
    """The tools list: of the client `where` names, else of any that is up, else as last kept."""
    if where:
        r = backend(cmd, "tools/list", {"arguments": where})
        if "result" not in r:
            raise RuntimeError((r.get("error") or {}).get("message"))
        return r["result"]
    cache = os.path.expanduser(f"~/.cache/osrs-devtools/tools-{name}.json")
    port = desktop_up() if cmd[0].startswith("http") else None
    live = {} if port == "" else backend(cmd, "tools/list", {"arguments": {"port": port}} if port else {})
    if "result" in live:
        os.makedirs(os.path.dirname(cache), exist_ok=True)
        with open(cache, "w") as f:
            json.dump(live["result"], f)
        return live["result"]
    try:
        return json.load(open(cache))
    except (OSError, ValueError):
        return {"tools": SNAPSHOT["tools"]}


def listed(name, cmd, where):
    """The tools list; a desktop tool takes `port`, which names the client it acts on."""
    t = tools(name, cmd, where)
    if cmd[0].startswith("http"):
        for x in t.get("tools", []):
            x.setdefault("inputSchema", {"type": "object"}).setdefault("properties", {})["port"] = {
                "type": "string", "description": "your desktop, <port>-<key> as stack/desktop.py start printed it; a call without its key is refused"}
            if x["name"] == "walk_to":
                x["description"] = ("Walk to the tile at world x,y on the current plane, at any distance: minimap clicks of at most "
                                    f"{STEP} tiles until the player stands on it; an error names where it stopped when a click moves it no closer.")
    else:
        for x in t.get("tools", []):
            x.setdefault("inputSchema", {"type": "object"}).setdefault("properties", {})["serial"] = {
                "type": "string", "description": "adb serial of your mobile (stack/mobile.py start prints it); a call naming none is refused"}
    return t


def handle(name, cmd, line):
    try:
        msg = json.loads(line)
    except ValueError:
        return
    if "id" not in msg:   # notifications need no answer
        return
    try:
        answer(name, cmd, msg)
    except Exception as e:   # every request is answered: an exception left in a call's thread would leave it hanging
        reply(msg["id"], error={"code": -32000, "message": f"{type(e).__name__}: {e}"})


def answer(name, cmd, msg):
    method, params = msg.get("method"), msg.get("params") or {}
    if method == "initialize":
        reply(msg["id"], result={**SNAPSHOT["initialize"], "protocolVersion": params.get("protocolVersion")
                                 or SNAPSHOT["initialize"]["protocolVersion"]})
    elif method == "tools/list":
        reply(msg["id"], result=listed(name, cmd, {k: v for k, v in (params.get("arguments") or {}).items() if k in ("port", "serial")}))
    elif method == "ping":
        reply(msg["id"], result={})
    else:
        desk = cmd[0].startswith("http") and method == "tools/call"
        port = {"port": a["port"]} if "port" in (a := params.get("arguments") or {}) else {}
        if desk and not port:   # the URL's port is any run's desktop, never the caller's by default
            return reply(msg["id"], error={"code": -32602, "message": "name your desktop: `port`, <port>-<key> as stack/desktop.py start printed it"})
        if not cmd[0].startswith("http") and method == "tools/call" and not a.get("serial"):   # likewise any run's mobile
            return reply(msg["id"], error={"code": -32602, "message": "name your mobile's adb `serial` (stack/mobile.py start prints it)"})
        r = walk(cmd, params) if desk and params.get("name") == "walk_to" else \
            (patient if method == "tools/call" and READ.match(params.get("name", "")) else backend)(cmd, method, params)
        if desk and params.get("name") != "get_client_state" and "result" in r:
            r = session(cmd, port, r)
        reply(msg["id"], **({"result": r["result"]} if "result" in r else {"error": r.get("error")}))


def main():
    name, cmd = sys.argv[1], sys.argv[2:]
    for line in sys.stdin:
        if line.strip():
            if cmd[0].startswith("http"):
                threading.Thread(target=handle, args=(name, cmd, line)).start()
            else:
                handle(name, cmd, line)


if __name__ == "__main__":
    main()
