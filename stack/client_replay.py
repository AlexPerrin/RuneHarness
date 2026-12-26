#!/usr/bin/env python3
"""Replay client changes' scenarios on the merged tree's APK (docs/ARCHITECTURE.md "Stack"): a mobile of its own on the test
server that runs, logged in, then gone. Run by land.py in the merged worktree, whose ./check left build/check/client.apk.

  stack/client_replay.py <server> [<change>...]
  stack/client_replay.py <server> --release      the tree's ./check --release APK, as a release is used: a new install, a
                                                 start after a force-stop, an install over itself; always sampled; passed, its
                                                 sha256 is recorded (state/stack/release-replayed), which hd card asks of an APK
With no scenario it still proves the build: the app installs, signs in and draws the game, on a network seen closed. Either
way the device's log must hold no exception the plugin host caught for a plugin, nor a crash of the app. A tree whose
network inputs (NETWORK below) no sample has passed yet is sampled too (stack/network.py): once they pass, the next tree
that changes none of them is not sampled again.
exit 0 all passed · 1 FAIL lines · 75 no server, no mobile
"""
import hashlib
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "harness")]


NETWORK = ("tools/patch_telemetry.py", "tools/repack.sh", "store.sha256")   # what decides the hosts an APK asks for


def network_inputs(checkout: str) -> str:
    h = hashlib.sha256()
    for f in NETWORK:
        h.update(open(os.path.join(checkout, f), "rb").read() if os.path.exists(os.path.join(checkout, f)) else b"-")
    return h.hexdigest()[:16]


THROWN = re.compile(r"osrsrl-host\s*: (uncaught exception in event subscriber|client thread task threw)|FATAL EXCEPTION|Fatal signal")


def thrown(log: str) -> list:
    """A FAIL line for each kind of exception in a logcat: the line that names it and the first of its trace."""
    lines, out = log.splitlines(), {}
    for n, l in enumerate(lines):
        if m := THROWN.search(l):
            cause = next((x.split(": ", 1)[-1].strip() for x in lines[n + 1:n + 4] if "Exception" in x or "Error" in x), "")
            out.setdefault((m.group(1) or m.group(0), cause), None)
    return [f"FAIL client/exception {what}: {cause}".rstrip(": ") + " -> the plugin host's log must be clean on a new install" for what, cause in out]


def as_released(adb, login, apk: str) -> list:
    """The starts a release must survive after its first: FAIL lines."""
    import mobile
    said, starts = [], []
    run = login.run
    # a start clears the log: what it held is checked first. A release is not debuggable, so no sign-in can be written into it: by the browser
    login.run = lambda: (starts.append(adb("logcat", "-d", "-v", "threadtime")), run(True))[1]

    adb("shell", "am", "force-stop", mobile.PKG)
    if (got := login.run()) != "LOGGED_IN":
        said.append(f"FAIL client/restart after a force-stop: {got} -> the app must start and sign in again")
    if "Success" not in (out := adb("install", "-r", mobile.win(apk))):
        said.append(f"FAIL client/upgrade the APK does not install over itself: {out.strip()[-200:]} -> same signature, same or higher versionCode")
    elif (got := login.run()) != "LOGGED_IN":
        said.append(f"FAIL client/upgrade after an install over itself: {got} -> the app must keep its data and sign in")
    return said + thrown("\n".join(starts))


def main(name: str, slugs: list) -> int:
    release = slugs == ["--release"]
    slugs = [] if release else slugs
    checkout = os.getcwd()
    os.environ["CLIENT_BUILD"] = os.path.join(checkout, "build", "check")
    import mobile   # reads CLIENT_BUILD
    import server
    who = os.path.basename(checkout)
    passed, inputs = os.path.join(server.STATE, "network-sampled"), network_inputs(checkout)
    sample = release or inputs not in (open(passed).read().split() if os.path.exists(passed) else ())
    try:
        serial = mobile.start(name, browser=release, who=who, sample=sample)
        code = 0
        if slugs:
            r = subprocess.run([sys.executable, os.path.join(HERE, "verify.py"), *slugs], env={**os.environ, "HD_MOBILE": json.dumps({"serial": serial})}, stdout=subprocess.PIPE, text=True)
            print(r.stdout, end="")
            code = r.returncode
        import mobile_login
        apk = os.path.join(os.environ["CLIENT_BUILD"], "client.apk")
        first = ""
        if release:
            on = server.labels(name)
            first = mobile_login.device(serial)("logcat", "-d", "-v", "threadtime")   # each start clears the device's log
            if said := as_released(mobile_login.device(serial), mobile_login.Login(mobile_login.device(serial), name + who, on["hd.http"], server.container(name)), apk):
                print("\n".join(said))
                code = 1
        log = first + mobile_login.device(serial)("logcat", "-d", "-v", "threadtime")
        open(os.path.join(os.environ["CLIENT_BUILD"], "replay.logcat"), "w").write(log)
        if code in (0, 1) and (bad := thrown(log)):
            print("\n".join(bad))
            code = 1
        if sample and code in (0, 1):
            import network
            adb = mobile_login.device(serial)
            uid = re.search(r"uid:(\d+)", adb("shell", "pm", "list", "packages", "-U", mobile.PKG))[1]
            dns, sockets = network.collect(adb)
            for n, text in (("dns", dns), ("sockets", sockets)):
                open(os.path.join(os.environ["CLIENT_BUILD"], f"replay.{n}.txt"), "w").write(text)
            said = network.findings(dns, sockets, uid, mobile.ALLOWED)
            print("\n".join(said))
            if any(l.startswith("FAIL") for l in said):
                code = 1
            elif code == 0:
                with open(passed, "a") as f:
                    f.write(inputs + "\n")
                if release:
                    with open(os.path.join(server.STATE, "release-replayed"), "a") as f:
                        f.write(hashlib.sha256(open(apk, "rb").read()).hexdigest() + "\n")
        return code
    except server.Failed as e:
        print(e)
        return 75
    finally:
        mobile.stop(name, who=who)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2:]))
