#!/usr/bin/env python3
"""Replay client changes' scenarios on the merged tree's APK (docs/ARCHITECTURE.md "Stack"): a mobile of its own on the test
server that runs, logged in, then gone. Run by land.py in the merged worktree, whose ./check left build/check/client.apk.

  stack/client_replay.py <server> [<change>...]
With no scenario it still proves the build: the app installs, signs in and draws the game, on a network seen closed. Either
way the device's log must hold no exception the plugin host caught for a plugin, nor a crash of the app.
exit 0 all passed · 1 FAIL lines · 75 no server, no mobile
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "harness")]


THROWN = re.compile(r"osrsrl-host\s*: (uncaught exception in event subscriber|client thread task threw)|FATAL EXCEPTION|Fatal signal")


def thrown(log: str) -> list:
    """A FAIL line for each kind of exception in a logcat: the line that names it and the first of its trace."""
    lines, out = log.splitlines(), {}
    for n, l in enumerate(lines):
        if m := THROWN.search(l):
            cause = next((x.split(": ", 1)[-1].strip() for x in lines[n + 1:n + 4] if "Exception" in x or "Error" in x), "")
            out.setdefault((m.group(1) or m.group(0), cause), None)
    return [f"FAIL client/exception {what}: {cause}".rstrip(": ") + " -> the plugin host's log must be clean on a new install" for what, cause in out]


def main(name: str, slugs: list) -> int:
    checkout = os.getcwd()
    os.environ["CLIENT_BUILD"] = os.path.join(checkout, "build", "check")
    import mobile   # reads CLIENT_BUILD
    import server
    who = os.path.basename(checkout)
    try:
        serial = mobile.start(name, who=who)
        code = 0
        if slugs:
            r = subprocess.run([sys.executable, os.path.join(HERE, "verify.py"), *slugs], env={**os.environ, "HD_MOBILE": json.dumps({"serial": serial})}, stdout=subprocess.PIPE, text=True)
            print(r.stdout, end="")
            code = r.returncode
        import mobile_login
        log = mobile_login.device(serial)("logcat", "-d", "-v", "threadtime")
        open(os.path.join(os.environ["CLIENT_BUILD"], "replay.logcat"), "w").write(log)
        if code in (0, 1) and (bad := thrown(log)):
            print("\n".join(bad))
            code = 1
        return code
    except server.Failed as e:
        print(e)
        return 75
    finally:
        mobile.stop(name, who=who)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2:]))
