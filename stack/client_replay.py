#!/usr/bin/env python3
"""Replay client changes' scenarios on the merged tree's APK (docs/ARCHITECTURE.md "Stack"): a mobile of its own on the test
server that runs, logged in, then gone. Run by land.py in the merged worktree, whose ./check left build/check/client.apk.

  stack/client_replay.py <server> [<change>...]
With no scenario it still proves the build: the app installs, signs in and draws the game, on a network seen closed.
exit 0 all passed · 1 FAIL lines · 75 no server, no mobile
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "harness")]


def main(name: str, slugs: list) -> int:
    checkout = os.getcwd()
    os.environ["CLIENT_BUILD"] = os.path.join(checkout, "build", "check")
    import mobile   # reads CLIENT_BUILD
    import server
    who = os.path.basename(checkout)
    try:
        serial = mobile.start(name, who=who)
        if not slugs:
            return 0
        r = subprocess.run([sys.executable, os.path.join(HERE, "verify.py"), *slugs], env={**os.environ, "HD_MOBILE": json.dumps({"serial": serial})}, stdout=subprocess.PIPE, text=True)
        print(r.stdout, end="")
        return r.returncode
    except server.Failed as e:
        print(e)
        return 75
    finally:
        mobile.stop(name, who=who)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2:]))
