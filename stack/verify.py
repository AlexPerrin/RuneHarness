#!/usr/bin/env python3
"""Replay the scenarios of one or more changes on running clients (docs/ARCHITECTURE.md "Verify").

  stack/verify.py <change>...
A criterion with `steps` runs on each client it names, one devtools call after another over that client's MCP server
(hd.yaml `clients`). A step fails on what it observed: a tool error, a wait_for that was not met, or a value that is not
the one `expect` names. exit 0 all passed · 1 FAIL lines · 75 a client never answered
"""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "harness"))
import facts  # noqa: E402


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

    def call(self, tool: str, arguments: dict):
        """(ok, value): the tool's own word on whether it worked, and its answer parsed where it is JSON."""
        r = self.ask("tools/call", {"name": tool, "arguments": arguments})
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


def differs(want, got, at="") -> str:
    """'' when got holds everything want names, else the first place it does not."""
    if isinstance(want, dict):
        if not isinstance(got, dict):
            return f"{at or 'answer'} is {got!r}, not an object"
        return next((d for k, v in want.items() if (d := differs(v, got.get(k), f"{at}.{k}".lstrip(".")))), "")
    if isinstance(want, str) and isinstance(got, str):
        return "" if want in got else f"{at or 'answer'} is {got[:120]!r}, without {want!r}"
    return "" if want == got else f"{at or 'answer'} is {got!r}, not {want!r}"


def replay(client: Client, where: dict, steps: list) -> str:
    """'' when every step holds, else the first that does not. where: the arguments naming this change's own client."""
    for n, s in enumerate(steps, 1):
        ok, got = client.call(s["tool"], {**where, **s.get("arguments", {})})
        if not ok:
            why = str(got)[:200]
        elif isinstance(got, dict) and got.get("met") is False:
            why = f"never happened: {json.dumps(s.get('arguments', {}))}"
        else:
            why = differs(s["expect"], got) if "expect" in s else ""
        if why:
            return f"step {n} {s['tool']}: {why}"
    return ""


def main(slugs: list) -> int:
    cfg, all, clients, failed = facts.config(), None, {}, 0
    all = facts.changes(cfg)
    try:
        for slug in slugs:
            for x in all[slug].criteria:
                for on in x.get("on", ["desktop"]) if x.get("steps") else ():
                    if on not in clients:
                        if on not in cfg.clients:
                            raise NoClient(f"hd.yaml names no client {on}")
                        clients[on] = Client(on, cfg.clients[on])
                    why = replay(clients[on], json.loads(os.environ.get(f"HD_{on.upper()}", "{}")), x["steps"])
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
