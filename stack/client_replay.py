#!/usr/bin/env python3
"""Replay client changes' scenarios on the merged tree's APK (docs/ARCHITECTURE.md "Stack"): a mobile of its own on the test
server that runs, logged in, then gone. Run by land.py in the worktree whose ./check left build/check/client.apk. A tree of another game
revision than that server's is played on one of its own, of the branch revision/<n> of the server's repo (server.of_revision), gone after it.
There alone an account may be an administrator, as it goes with the server: the API probe's is, and a mobile_admin scenario's.

  stack/client_replay.py <server> [<change>...]
  stack/client_replay.py <server> --release      the tree's ./check --release APK, as a release is used: a new install, a
                                                 start after a force-stop, an install over itself; always sampled; passed, its
                                                 sha256 is recorded (state/stack/release-replayed), which hd card asks of an APK
The probe plays a desktop beside the phone: the phone starts once Windows has the memory of both, and goes where the desktop's is gone by then (stack/memory.py).
Each scenario, and the API probe after them, starts on the app as newly installed, with an account of its own (stack/mobile.py again).
With no scenario it still proves the build: the app installs, signs in and draws the game, on a network seen closed. Then
the tree's API probe runs (`probe` below): its report is the measure of the client's API units. Either
way the device's log must hold no exception the plugin host caught for a plugin, nor a crash of the app. A tree whose
network inputs (NETWORK below) no sample has passed yet is sampled too (stack/network.py): once they pass, the next tree
that changes none of them is not sampled again.
exit 0 all passed · 1 FAIL lines · 75 no server, no mobile
"""
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "harness")]


ADMIN = "mobile_admin"   # hd.yaml `clients`: the phone with administrator rights
NETWORK = ("tools/patch_telemetry.py", "tools/repack.sh", "store.sha256", "host/src/net/runelite/host/NetGuard.java", "host/src/net/runelite/host/NetScan.java",
           "host/src/okhttp3/internal/http/RealInterceptorChain.java")   # what decides the hosts an APK asks for: its own, and the gate on its plugins' requests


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
    # a start clears the log: what it held is checked first. The sign-in the first start saved must still be there: it is not written again
    login.seed = lambda: None
    login.run = lambda: (starts.append(adb("logcat", "-d", "-v", "threadtime")), run())[1]

    got = "LOGGED_IN"   # the first start's

    def ended(act):   # a player that logged in: the server keeps a killed app's player until it logs it out, and refuses the account's next login until then
        since = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
        out = act()
        while got == "LOGGED_IN" and not login.left(since):
            time.sleep(1)
        return out
    ended(lambda: adb("shell", "am", "force-stop", login.package))
    if (got := login.run()) != "LOGGED_IN":
        said.append(f"FAIL client/restart after a force-stop: {got} -> the app must start and sign in again")
    if "Success" not in (out := ended(lambda: adb("install", "-r", mobile.win(apk)))):
        said.append(f"FAIL client/upgrade the APK does not install over itself: {out.strip()[-200:]} -> same signature, same or higher versionCode")
    elif (got := login.run()) != "LOGGED_IN":
        said.append(f"FAIL client/upgrade after an install over itself: {got} -> the app must keep its data and sign in")
    return said + thrown("\n".join(starts))


WRITTEN = ("host", "build", "out", "apk", "devtools", "devtools-build")   # of re/: what a build writes, each checkout's own


def stored(checkout: str) -> None:
    """The client's re/ (what git does not hold: RuneLite's jars, the tools), linked into a worktree as its ./check links it.
    The kept build of a passed tree comes to a worktree ./check never ran in, and the API probe reads the store too."""
    import server
    re_ = os.path.join(checkout, "re")
    if os.path.exists(os.path.join(re_, "runelite")):
        return
    git = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=checkout, capture_output=True, text=True).stdout.strip()
    store = os.environ.get("OSRS_RE") or os.path.join(os.path.dirname(git), "re")
    if not os.path.isdir(os.path.join(store, "runelite")):
        raise server.Failed(f"no store of the client at {store}: the API probe reads its runelite/")
    os.makedirs(re_, exist_ok=True)
    for n in os.listdir(store):
        if n not in WRITTEN and not os.path.lexists(os.path.join(re_, n)):
            os.symlink(os.path.join(store, n), os.path.join(re_, n))


CONCLUSIVE = ("pass", "mismatch")   # what a call on a live instance showed; unreached and skipped show nothing of the method


def rows(path: str) -> tuple:
    """A probe report's header lines and {(interface, method): its row}."""
    try:
        lines = open(path).read().splitlines()
    except OSError:
        return [], {}
    return [l for l in lines if l.startswith("#")], {tuple(l.split("\t")[:2]): l for l in lines if l and not l.startswith("#") and not l.startswith("interface\t")}


def probe(checkout: str, serial: str, who: str) -> list:
    """The tree's API probe on the mobile that runs its APK (the product's tools/api-probe.sh): every RuneLite API method called
    on a live instance in the app. Its report is kept for the tree (state/probe/<tree>.tsv), each method with its last
    conclusive result: what the report of live's tree had, unless this run showed otherwise. Before any landing has left
    one, that is the report of the prepared session (evidence/client-api/api-probe.tsv, or $API_PROBE). A method that passed
    on live and does not here is a FAIL line."""
    import store
    folder = os.path.join(store.STATE, "probe")
    stored(checkout)
    out = os.path.join(os.environ["CLIENT_BUILD"], "probe")
    r = subprocess.run(["tools/api-probe.sh", out], cwd=checkout, env={**os.environ, "ANDROID_SERIAL": serial}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if r.returncode:
        return [f"FAIL verify/api@probe {who}: the probe did not finish: {r.stdout.strip().splitlines()[-1] if r.stdout.strip() else 'no output'} -> tools/api-probe.sh"]
    head, now = rows(os.path.join(out, "api-probe.tsv"))
    live = subprocess.run(["git", "rev-parse", os.environ.get("HD_LIVE", "HEAD") + "^{tree}"], cwd=checkout, capture_output=True, text=True).stdout.strip()
    seed = os.environ.get("API_PROBE") or os.path.join(os.environ.get("HD_ROOT", os.path.dirname(HERE)), "evidence/client-api/api-probe.tsv")
    _, was = rows(kept if os.path.exists(kept := os.path.join(folder, live + ".tsv")) else seed)   # no report of live yet: the prepared session's
    said, kept = [], {}
    for key, row in now.items():
        old, result = was.get(key, ""), row.split("\t")[2]
        if old and old.split("\t")[2] == "pass" and result not in ("pass", "unreached", "skipped"):
            said.append(f"FAIL verify/api@probe {who}: {key[0].removeprefix('net.runelite.api.')}.{key[1]} passed on live and is now {result}: {row.split(chr(9))[-1][:160]} -> tools/api-probe.sh")
        kept[key] = old if old and result not in CONCLUSIVE else row
    os.makedirs(folder, exist_ok=True)
    tree = os.environ.get("HD_TREE") or subprocess.run(["git", "rev-parse", "HEAD^{tree}"], cwd=checkout, capture_output=True, text=True).stdout.strip()
    with open(os.path.join(folder, tree + ".tsv"), "w") as f:
        f.write("\n".join([*head, "interface\tmethod\tresult\tnative\tevidence", *kept.values()]) + "\n")
    n = sum(1 for x in kept.values() if x.split("\t")[2] == "pass")
    return said or [f"ok {who} api@probe {n} of {len(kept)} methods pass ({sum(1 for x in now.values() if x.split(chr(9))[2] == 'pass')} shown by this run)"]


def revision(checkout: str) -> str:
    """The game revision of the tree's official build, by the APK pair it is made of; '' where it names none."""
    try:
        with open(os.path.join(checkout, "store.sha256")) as f:
            return m[1] if (m := re.search(r" (\d+)\.\d+/base\.apk", f.read())) else ""
    except FileNotFoundError:
        return ""


def main(name: str, slugs: list) -> int:
    import desktop
    import server
    rev = revision(os.getcwd())
    with server.used(name):   # no deploy replaces it under the replay; what is read of the server is read after the wait
        if server.labels(name).get("hd.revision", rev) == rev or not rev:
            return play(name, slugs)
    own = os.path.basename(os.getcwd())   # a client speaks one revision: a server of its own, its database with it, gone after
    try:
        desktop.stop(own)   # a dead replay's of this name, whose memory this one's API probe would wait for; its phone and its server are replaced
        server.up(own, server.of_revision(rev, f"server-{own}"), owner=os.getpid())
        return play(own, slugs, own=True)
    except server.Failed as e:
        print(e)
        return 75
    finally:
        server.down(own)


def play(name: str, slugs: list, own: bool = False) -> int:
    """own: the server is this replay's alone, so an administrator's account does not outlive it."""
    release = slugs == ["--release"]
    slugs = [] if release else slugs
    checkout = os.getcwd()
    os.environ["CLIENT_BUILD"] = os.path.join(checkout, "build", "check")
    import contextlib
    import facts
    import memory
    import mobile   # reads CLIENT_BUILD
    import mobile_login
    import server
    import verify
    who = os.path.basename(checkout)
    passed, inputs = os.path.join(server.STATE, "network-sampled"), network_inputs(checkout)
    sample = release or inputs not in (open(passed).read().split() if os.path.exists(passed) else ())

    def sitting(plays: list, promise: str, how: str) -> tuple:
        """(exit, whether the probe is still to play) of one phone: the scenarios, then the probe where its desktop's memory is still there. how: its logs are written, or added."""
        account = f"{name}{who}{time.time_ns()}"   # one no replay has played
        serial, played = mobile.start(name, who=who, sample=sample, account=account, plays=max(len(plays), 1),
                                      admin=plays[0][2] == ADMIN if plays else own and probes)
        code, first, waits = 0, "", False

        def again(admin: bool) -> str:
            """The app at a first login of an account no one has played, so nothing an earlier scenario left decides what comes next."""
            nonlocal first
            first += mobile_login.device(serial)("logcat", "-d", "-v", "threadtime")   # each start clears the device's log
            return mobile.again(name, who, admin)[1]
        for n, (s, one, client) in enumerate(plays):
            if s in refused and os.environ.get("HD_PREMISE"):   # a premise asks only whether anything of the change is refused
                continue
            if n:
                played = again(client == ADMIN)
            r = subprocess.run([sys.executable, os.path.join(HERE, "verify.py"), one], env={**os.environ, f"HD_{client.upper()}": json.dumps({"serial": serial, "account": played})}, stdout=subprocess.PIPE, text=True)
            print(r.stdout, end="")
            if r.returncode == 1 and "FAIL " not in r.stdout:   # it ended on an error of its own: nothing was played
                raise server.Failed(f"verify.py could not play {one}")
            if r.returncode == 1:
                refused.add(s)
            code = r.returncode or code
            if r.returncode not in (0, 1):
                break
        if code == 0 and probes and not memory.fits(promise):
            print("the phone goes, as Windows no longer has the memory of the API probe's desktop beside it: the probe is played on another, once it has that of both", file=sys.stderr, flush=True)
            waits = True
        elif code == 0 and probes:
            if plays:
                again(own)
            said = probe(checkout, serial, slugs[0] if slugs else who)
            print("\n".join(said))
            code = 1 if said[0].startswith("FAIL") else 0
        apk = os.path.join(os.environ["CLIENT_BUILD"], "client.apk")
        if release:
            on = server.labels(name)
            first = mobile_login.device(serial)("logcat", "-d", "-v", "threadtime")
            if said := as_released(mobile_login.device(serial), mobile_login.Login(mobile_login.device(serial), mobile.package(mobile.directory(name, who)), account, on["hd.http"], server.container(name)), apk):
                print("\n".join(said))
                code = 1
        log = first + mobile_login.device(serial)("logcat", "-d", "-v", "threadtime")
        open(os.path.join(os.environ["CLIENT_BUILD"], "replay.logcat"), how).write(log)
        if code in (0, 1) and (bad := thrown(log)):
            print("\n".join(bad))
            code = 1
        if sample and code in (0, 1):
            import network
            adb = mobile_login.device(serial)
            dns, sockets = network.collect(adb)
            for n, text in (("dns", dns), ("sockets", sockets)):
                open(os.path.join(os.environ["CLIENT_BUILD"], f"replay.{n}.txt"), how).write(text)
            said = network.findings(dns, sockets, network.uid(adb, mobile.package(mobile.directory(name, who))), mobile.ALLOWED)
            print("\n".join(said))
            if any(l.startswith("FAIL") for l in said):
                code = 1
            elif code == 0 and not waits:
                with open(passed, "a") as f:
                    f.write(inputs + "\n")
                if release:
                    with open(os.path.join(server.STATE, "release-replayed"), "a") as f:
                        f.write(hashlib.sha256(open(apk, "rb").read()).hexdigest() + "\n")
        return code, waits and code == 0

    try:
        all, refused = facts.changes(facts.config()) if slugs else {}, set()
        plays = [(s, f"{s}/{x['id']}@{c}", c) for s in slugs for x, c in verify.plays(all[s])]
        if not own and (admins := [one for _, one, c in plays if c == ADMIN]):
            raise server.Failed(f"{', '.join(admins)}: no account of the server {name} is made an administrator, it would stay one there")
        probes = not release and os.path.exists(os.path.join(checkout, "tools", "api-probe.sh"))   # a release's tree was probed at its landing
        how = "w"
        while True:
            with memory.promised("phone", name, who, plays=max(len(plays), 1), also="desktop") if probes else contextlib.nullcontext("") as promise:
                os.environ["HD_PROMISE"] = promise   # the phone and the probe's desktop start on it
                try:
                    code, waits = sitting(plays, promise, how)
                finally:
                    mobile.stop(name, who=who)
            if not waits:
                return code
            plays, how = [], "a"
    except server.Failed as e:
        print(e)
        return 75


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2:]))
