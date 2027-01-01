#!/usr/bin/env python3
"""Replay the scenarios of one or more changes on running clients (docs/ARCHITECTURE.md "Verify").

  stack/verify.py [--read] <change>[/<scenario>[@<client>]]...
A criterion with `steps` runs on each client it names, one devtools call after another over that client's MCP server
(hd.yaml `clients`). A step fails on what it observed: a tool error, a wait_for that was not met, or a value that is not
the one `expect` names. A step with an argument its tool does not read fails unplayed: the tool would ignore it, and the
scenario pass on less than it says; so does a run_batch that holds one. The step `relog` is this program's own: it logs the client out by its button, unless
it stands at its login screen, and in again to the same character, in the same process. It puts nothing back between two scenarios: stack/replay.py and stack/client_replay.py ask for one at a time, each at a
first login. {account} in a step is the account of the client that plays it; --read is that check alone, with no client running: a step of a
change to the client itself may use what no client has yet, and each such use is said in an `adds` line. exit 0 all passed · 1 FAIL lines · 75 a client never answered
"""
import json
import os
import re
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "harness"), os.path.join(ROOT, "stack")]
import desktop_login  # noqa: E402
import facts  # noqa: E402
import mobile  # noqa: E402
import server  # noqa: E402


# What each wait_for condition reads (McpTools.checkCondition, with the client's host/plugins/devtools patches).
NPC = {"npcIndex", "npcName", "actorName"}
READS = {**dict.fromkeys(("idle", "dialogue", "in_combat", "out_of_combat", "world", "menu", "hintarrow"), set()),
         "at_tile": {"x", "y", "range"}, "npc_dead": NPC, "interface_open": {"interfaceId"}, "interface_closed": {"interfaceId"},
         "chat_message": {"textContains"}, "hitsplat": {"actorName"}, "projectile": {"projectileId"}, "animation": NPC | {"animationId"},
         "spotanim": NPC | {"animationId"}, "var": {"type", "id", "value"}, "stat": {"skill"}, "game_state": {"state"},
         "object_spawn": {"objectId", "objectName"}, "object_despawn": {"objectId", "objectName"}, "interacting": {"source", "target"},
         "gfx": {"gfxId"}, "prayer": {"prayer", "on"}, "ticks": {"value"}, "spawn": {"npcName", "actorName"}, "despawn": {"npcName", "actorName"},
         "transform": {"npcName", "actorName"}, "loot": {"actorName"}, "overhead": {"actorName", "textContains"}, "xp": {"skill", "amount"},
         "container": {"containerId", "itemId", "value"}, "action": {"filter"}}


WAIT = 60_000   # the longest one call of wait_for waits, whatever its timeoutMs asks (McpTools.waitFor)
WHERE = {"port", "serial"}   # what names the change's own client: given at the replay, never by a step


class NoClient(Exception):
    pass


class Client:
    """One MCP server over stdio: newline-delimited JSON-RPC."""
    def __init__(self, name: str, argv: list):
        self.name, self.n = name, 0
        try:
            self.p = subprocess.Popen(argv, cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        except OSError as e:
            raise NoClient(f"{name}: {e}")
        self.ask("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "verify", "version": "1"}})
        self.send({"method": "notifications/initialized"})

    def send(self, msg: dict) -> None:
        try:
            self.p.stdin.write(json.dumps({"jsonrpc": "2.0", **msg}) + "\n")
            self.p.stdin.flush()
        except OSError:
            raise NoClient(f"{self.name}: its server ended")

    def ask(self, method: str, params: dict) -> dict:
        self.n += 1
        self.send({"id": self.n, "method": method, "params": params})
        for line in self.p.stdout:
            msg = json.loads(line)
            if msg.get("id") == self.n:
                if "error" in msg:
                    raise NoClient(f"{self.name}: {msg['error'].get('message')}")
                return msg["result"]
        raise NoClient(f"{self.name}: its server ended")

    def unread(self, steps: list, where: dict = {}, adds: list = None, batch: str = "") -> str:
        """'' when every step's tool reads every argument the step gives it, else the first that does not. where: the arguments naming
        the client that is to play them, whose own tools count, else any's. adds: takes what the client does not have, for a change that
        is to add it, in place of a refusal. batch: the step whose run_batch holds these."""
        def lacks(why: str) -> str:
            if adds is None:
                return why
            adds.append(why)
            return ""
        if not getattr(self, "tools", None):
            listed = self.ask("tools/list", {"arguments": where} if where else {})["tools"]
            self.tools = {t["name"]: set(t.get("inputSchema", {}).get("properties", {})) for t in listed}
            self.needs = {t["name"]: set(t.get("inputSchema", {}).get("required", ())) for t in listed}
            self.waits = {w for t in listed if t["name"] == "wait_for" for w in re.findall(r"\w+", (t["inputSchema"]["properties"].get("condition") or {}).get("description", ""))}
        for n, s in enumerate(steps, 1):
            n, tool, given = f"{batch}{n}", s["tool"], s.get("arguments", {})
            if tool == "relog":
                if batch or given or "expect" in s:
                    return f"step {n}: relog is a step of its own with no arguments and no expect"
                continue
            if tool not in self.tools:
                if why := lacks(f"step {n}: the client has no tool {tool}"):
                    return why
                continue
            if missing := sorted(self.needs[tool] - set(given) - WHERE):
                return f"step {n}: {tool} needs {', '.join(missing)}"
            what, ignored = tool, set(WHERE)
            if tool == "wait_for":
                on = given.get("condition")
                what = f"wait_for {on}"
                if on in READS:
                    ignored |= set().union(*READS.values()) - READS[on]   # an argument no condition here reads is one the client added since
                elif on not in self.waits and (why := lacks(f"step {n}: the client has no {what}")):
                    return why
                if given.get("timeoutMs", 0) > WAIT and (batch or on in ("ticks", "xp")):   # what lasts() cannot ask again
                    return f"step {n}: {what} waits {WAIT} ms at most {'in a run_batch: make it a step of its own' if batch else 'and counts from its own call: make it several'}"
            says = "step {}: {} does not read {}: say it with a step whose answer `expect` checks".format
            if lost := sorted(set(given) & ignored):
                return says(n, what, ", ".join(lost))
            if (new := sorted(set(given) - self.tools[tool])) and (why := lacks(says(n, what, ", ".join(new)))):
                return why
            if tool == "run_batch" and (why := self.unread(given["steps"], where, adds, f"{n}.")):
                return why
        return ""

    def call(self, tool: str, arguments: dict):
        """(ok, value): the tool's own word on whether it worked, and its answer parsed where it is JSON."""
        try:
            r = self.ask("tools/call", {"name": tool, "arguments": arguments})
        except NoClient as e:
            raise NoClient(f"{e}, asked {tool} {json.dumps({k: v for k, v in arguments.items() if k not in WHERE})}")
        text = "\n".join(c["text"] for c in r.get("content", []) if c.get("type") == "text")
        try:
            value = json.loads(text)
        except ValueError:
            value = text
        return not r.get("isError"), value

    def close(self):
        self.p.stdin.close()
        self.p.wait()
        self.p.stdout.close()


def asked(what: str) -> tuple:
    """(change, scenario, client) of <change>[/<scenario>[@<client>]], '' for what is not said."""
    slug, _, one = what.partition("/")
    return slug, *one.partition("@")[::2]


def plays(c: facts.Change) -> list:
    """(criterion, client) of each play of a change's scenarios, in order."""
    return [(x, on) for x in c.criteria if x.get("steps") for on in x.get("on", ["desktop"])]


def differs(want, got, at="") -> str:
    """'' when got holds everything want names, else the first place it does not."""
    if isinstance(want, dict) and list(want) == ["any"]:   # the game picks: one of these is there
        return "" if any(not differs(w, got) for w in want["any"]) else f"{at or 'answer'} is none of the {len(want['any'])} it may be: {differs(want['any'][0], got)}"
    if isinstance(want, dict):
        if not isinstance(got, dict):
            return f"{at or 'answer'} is {got!r}, not an object"
        return next((d for k, v in want.items() if (d := differs(v, got.get(k), f"{at}.{k}".lstrip(".")))), "")
    if isinstance(want, list) and isinstance(got, list):   # each wanted item is among those there
        return next((f"{at or 'answer'} has no {w!r}" for w in want if all(differs(w, g) for g in got)), "")
    if isinstance(want, (str, list)) and isinstance(got, str):   # a list: its parts, in this order
        parts = re.compile(".*?".join(re.escape(w) for w in ([want] if isinstance(want, str) else want)), re.S)
        return "" if parts.search(got) or parts.search(re.sub(r"<[^>]*>", "", got.replace("<br>", " "))) else f"{at or 'answer'} is {got[:120]!r}, without {want!r}"
    return "" if want == got else f"{at or 'answer'} is {got!r}, not {want!r}"


def unmet(tool: str, asked: dict, got, expect=None) -> str:
    """'' unless a wait of this call ended without what it waited for. A run_batch counts such a wait done: each of its own is
    refused too, but one that an item of expect's steps names as not met, and it alone: the item would not hold had that wait been met."""
    if not isinstance(got, dict):
        return ""
    if tool != "run_batch":
        return f"never happened: {json.dumps(asked)}" if got.get("met") is False else ""
    rows, wanted, never = got.get("steps") or [], expect.get("steps") if isinstance(expect, dict) else None, []
    for n, (s, r) in enumerate(zip(asked.get("steps", []), rows)):
        try:
            text = r["result"]["content"][0]["text"]
            why = unmet(s["tool"], s.get("arguments", {}), json.loads(text))
        except (KeyError, IndexError, TypeError, ValueError):   # the step failed, or its answer is not JSON
            continue
        if why:
            met = {**r, "result": {**r["result"], "content": [{**r["result"]["content"][0], "text": re.sub(r'("met"\s*:\s*)false', r"\1true", text)}]}}
            others = [*rows[:n], met, *rows[n + 1:]]
            if not any(not differs([w], rows) and differs([w], others) for w in (wanted if isinstance(wanted, list) else [])):
                never.append(f"its step {n + 1} {s['tool']}: {why}")
    return "; ".join(never)


def named(said, account: str):
    """A step's value with {account}, in each string it holds, the name of the account that plays it."""
    if isinstance(said, dict):
        return {k: named(v, account) for k, v in said.items()}
    if isinstance(said, list):
        return [named(v, account) for v in said]
    return said.replace("{account}", account) if isinstance(said, str) else said


WALK = 60   # seconds a walk that set off has to arrive


def arrives(client: Client, where: dict, x: int, y: int, within: float) -> bool:
    """Whether the player comes to stand on x,y or beside it. Read, never waited for: a wait_for that ends moves on what the next one
    counts from (McpTools' mark), so what the walk caused would be hidden from the scenario's own wait after it."""
    end = time.monotonic() + within
    while True:
        ok, at = client.call("get_client_state", where)
        if ok and isinstance(at, dict) and "worldX" in at and max(abs(at["worldX"] - x), abs(at["worldY"] - y)) <= 1:
            return True
        if time.monotonic() >= end:
            return False
        time.sleep(.1)


def lasts(client: Client, given: dict) -> tuple:
    """client.call of a wait_for, asked again while it is unmet for what is left of its timeoutMs. One that ended unmet leaves the mark's first
    event where it was, and the values it compares with were unchanged (McpTools' Wait.end), so nothing is lost between two."""
    left = given.get("timeoutMs", 0)
    while True:
        ok, got = client.call("wait_for", {**given, "timeoutMs": left} if left else given)
        left -= got.get("waitedMs", left) if ok and isinstance(got, dict) and got.get("met") is False else left
        if left <= 0:
            return ok, got


def replay(client: Client, where: dict, steps: list) -> str:
    """'' when every step holds, else the first that does not. where: the arguments naming this change's own client."""
    for n, s in enumerate(steps, 1):
        if s["tool"] == "relog":
            try:
                why = desktop_login.relog(where["port"]) if "port" in where else mobile.relog(where["serial"])
            except server.Failed as e:
                raise NoClient(f"{client.name}: {e}, step {n}")
            if why:
                return f"step {n} relog: {why}"
            continue
        try:
            given = {**where, **s.get("arguments", {})}
            ok, got = lasts(client, given) if s["tool"] == "wait_for" else client.call(s["tool"], given)
        except NoClient as e:
            raise NoClient(f"{e}, step {n}")
        if s["tool"] == "walk_to":   # judged by where the player comes to stand: a mobile's answers as it sets off, a desktop's fails a tile short
            ok = arrives(client, where, s["arguments"]["x"], s["arguments"]["y"], WALK if ok else 0)   # not there: the walk's own words name where it stopped
        if not ok:
            why = str(got)[:200]
        elif not (why := unmet(s["tool"], s.get("arguments", {}), got, s.get("expect"))):
            why = differs(s["expect"], got) if "expect" in s else ""
        if why:
            return f"step {n} {s['tool']}: {why}"
    return ""


def main(slugs: list) -> int:
    read, slugs = "--read" in slugs, [s for s in slugs if s != "--read"]
    cfg, all, clients, failed = facts.config(), None, {}, 0
    all = facts.changes(cfg)
    try:
        for slug, only, client in map(asked, slugs):
            if only and not any(x["id"] == only for x, _ in plays(all[slug])):   # edited since it was asked for
                raise NoClient(f"{slug} has no scenario {only}")
            before = failed
            for x, on in plays(all[slug]):
                if failed > before and os.environ.get("HD_PREMISE"):   # a premise asks only whether anything of the change is refused
                    break
                if only in ("", x["id"]) and client in ("", on):
                    if on not in clients:
                        if on not in cfg.clients:
                            raise NoClient(f"hd.yaml names no client {on}")
                        clients[on] = Client(on, cfg.clients[on])
                    where = json.loads(os.environ.get(f"HD_{on.upper()}", "{}"))
                    account = where.pop("account", "")   # no tool's argument
                    if not account and not read and named(x["steps"], "") != x["steps"]:   # typed as written it is another player's name
                        raise NoClient(f"{on}: its account is not given, which {slug} {x['id']} names: HD_{on.upper()} takes it as `account`")
                    adds = [] if read and all[slug].repo.built else None   # a repo whose check builds the client: the replay asks the one it built
                    why = clients[on].unread(x["steps"], {} if read else where, adds)
                    for new in adds or ():
                        print(f"adds {slug} {x['id']}@{on}: {new.partition(': say it')[0]}")
                    if not why and not read:
                        try:
                            why = replay(clients[on], where, named(x["steps"], account))
                        except NoClient as e:
                            raise NoClient(f"{e}, in {slug} {x['id']}")
                    print(f"FAIL verify/{x['id']}@{on} {slug}: {why} -> {x['source']}" if why else f"ok {slug} {x['id']}@{on}")
                    failed += bool(why)
    except NoClient as e:
        print(f"no client: {e}")
        return 75
    finally:
        for c in clients.values():
            c.close()
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
