#!/usr/bin/env python3
"""The mobile of a test server (docs/ARCHITECTURE.md "Stack"): our APK on an Android emulator, on Windows through WSL interop.

  stack/mobile.py start <name> [browser|admin] [as <who>]   an emulator on server-of-<name>, logged in; prints its adb serial and account. browser: signed
                                           in at Central's form (a change that touches sign-in), not seeded. admin: its account, one
                                           of its own, an administrator before its first login. as: one more mobile on that
                                           server, with an account of its own; CLIENT_BUILD: the directory of the client.apk and devtools.jar it runs
  stack/mobile.py again <name> [admin] [as <who>]  that mobile's app as newly installed, logged in with a new account; prints both
  stack/mobile.py stop <name> [as <who>]   gone
One phone runs at a time on this machine: a start waits for the one before it to end, and says for whose. A serial is not given
to another while a run that had it lives: adb asks no caller who it is, and a script of that run may still name it.
What runs is state/stack/<name>/mobile[-<who>]/: serial, emulator.pid and relay.pid (Windows'), launcher and owner (processes here), package (the app's, read from its APK), played (its process, when it last logged in and the seed of its account), their logs. The emulator resumes the
prepared phone read-only, so nothing of a run stays on it. Its only resolver and way out are stack/allow.py; the app is not
installed before every other host was seen to be out of reach.
"""
import base64
import contextlib
import glob
import hashlib
import os
import re
import shutil
import ssl
import subprocess
import sys
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mobile_login  # noqa: E402
import server  # noqa: E402
import facts  # noqa: E402
import hook  # noqa: E402
import memory  # noqa: E402
import room  # noqa: E402
import store  # noqa: E402
from desktop import copy, listening, win  # noqa: E402
from server import Failed, sh  # noqa: E402
from windows import SYS, Look, windows  # noqa: E402

SDK = os.environ.get("ANDROID_SDK", "/mnt/c/Users/Alex/AppData/Local/Android/Sdk")
ADB, PS = f"{SDK}/platform-tools/adb.exe", f"{SYS}/WindowsPowerShell/v1.0/powershell.exe"
BUILD = os.environ.get("CLIENT_BUILD", os.path.join(store.STATE, "client"))   # the live client's: client.apk, devtools.jar
PLUGINS = [os.path.expanduser(f"~/osrs-plugins-reverse/re/host/plugins/{p}.jar") for p in ("grounditems", "opponentinfo", "quest-helper")]
AVDS = os.environ.get("ANDROID_AVD_HOME", "/mnt/c/Users/Alex/.android/avd")
TEMPS = os.path.join(os.path.dirname(AVDS), "hd-temp")   # <port>/: what the emulator there writes, gigabytes; one that is killed deletes none of it
# GuestAngle: the game draws a black scene on the emulator's own GLES above API 35; without VulkanSnapshots no snapshot of it is saved
DRAWN = ["-lowram", "-no-boot-anim", "-gpu", "host", "-feature", "GuestAngle,VulkanSnapshots"]
ONE_PHONE = os.path.join(os.environ.get("HD_STATE") or os.path.expanduser("~/RuneHarness/state"), "emulator-port.lock")   # one phone at a time on this machine, whichever harness starts it: HD_STATE is a test's
ALLOWED = ("api.runelite.net", "static.runelite.net")   # stack/allow.py's
BLOCKED = ("legal.jagex.com auth.jagex.com oldschool.runescape.com www.runescape.com sdk.iad-01.braze.com cdn.cookielaw.org app-measurement.com "
           "firebaseinstallations.googleapis.com sdk-api-v1.singular.net google.com connectivitycheck.gstatic.com").split()
ADDRESSES = "8.8.8.8 1.1.1.1 142.250.80.46 104.26.8.233".split()   # Google DNS, Cloudflare DNS, google.com, runelite.net


def directory(name: str, who: str = "") -> str:
    return os.path.join(server.STATE, name, f"mobile-{who}" if who else "mobile")


def read(d: str, name: str) -> str:
    try:
        return open(f"{d}/{name}").read().strip()
    except OSError:
        return ""


def package(d: str) -> str:
    """The app's package on that phone, as its start read it from the APK."""
    if not (said := read(d, "package")):
        raise Failed(f"{d} does not say which app its phone runs: start it again")
    return said


def packaged(apk: str) -> str:
    """The package an APK names itself."""
    if not (tools := glob.glob(f"{SDK}/build-tools/*/aapt2.exe")):
        raise Failed(f"no aapt2.exe in {SDK}/build-tools")
    said = windows(tools[0], "dump", "packagename", win(apk)).strip()
    if not re.fullmatch(r"\w+(\.\w+)+", said):
        raise Failed(f"aapt2 names no package of {apk}: {said[-300:]}")
    return said


def temps(serial: str) -> str:
    """The directory of its own of the emulator on that port."""
    return os.path.join(TEMPS, serial.removeprefix("emulator-"))


def udp53() -> dict:
    """{address: Windows pid} of each udp 53 bind."""
    rows = [x.split() for x in windows(f"{SYS}/netstat.exe", "-ano", "-p", "UDP").splitlines()]
    return {r[1][:-3]: r[-1] for r in rows if len(r) > 2 and r[0] == "UDP" and r[1].endswith(":53")}


def holder(port: str) -> str:
    """The Windows pid listening on a port."""
    m = re.search(rf"(?m)^\s*TCP\s+\S+:{port}\s+\S+\s+LISTENING\s+(\d+)", windows(f"{SYS}/netstat.exe", "-ano", "-p", "TCP"))
    return m[1] if m else ""


def kill(pid: str, image: str) -> None:
    """That process, if the pid is still that program's, until it is gone."""
    alive = lambda: pid and pid in windows(f"{SYS}/tasklist.exe", "/FO", "CSV", "/NH", "/FI", f"PID eq {pid}", "/FI", f"IMAGENAME eq {image}")
    while alive():
        windows(f"{SYS}/taskkill.exe", "/F", "/PID", pid, "/FI", f"IMAGENAME eq {image}", ok=lambda rc: True)
        time.sleep(1)


def resolver(d: str) -> str:
    """This mobile's own DNS relay on Windows, at the first loopback address with no udp 53 bind; it asks the one allow.py container."""
    held = udp53()
    dns = next(a for a in (f"127.0.0.{n}" for n in range(2, 255)) if a not in held)
    code = base64.b64encode(f"{open(f'{HERE}/allow-relay.ps1').read()}\n# {dns}".encode("utf-16-le")).decode()   # the address: no other relay's command line is this one's
    log = open(f"{d}/relay.log", "w")
    p = subprocess.Popen([PS, "-NoProfile", "-NonInteractive", "-EncodedCommand", code], cwd="/mnt/c", stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                         start_new_session=True, env={**os.environ, "ALLOW_DNS": dns, "WSLENV": ":".join(filter(None, [os.environ.get("WSLENV"), "ALLOW_DNS"]))})
    look = Look(p.args, p.kill)
    while "listening" not in read(d, "relay.log"):
        if p.poll() is not None or look.lost():
            raise Failed(f"the DNS relay did not bind {dns}: {read(d, 'relay.log')[:300]}")
        time.sleep(1)
    open(f"{d}/relay.pid", "w").write(udp53().get(dns, ""))
    now = hashlib.sha256(open(f"{HERE}/allow.py", "rb").read()).hexdigest()[:12]
    has = sh("docker", "inspect", "-f", '{{.State.Running}} {{index .Config.Labels "allow"}}', "mobile-allow", check=False)
    if not has:
        sh("docker", "run", "-d", "--rm", "--name", "mobile-allow", "--label", f"allow={now}", "--add-host", "host.docker.internal:host-gateway",
           "-p", "127.0.0.1:8053:53/tcp", "-p", "127.0.0.1:443:443", "-v", f"{HERE}/allow.py:/allow.py:ro", "python:3.13-alpine", "python", "/allow.py")
        while "listening" not in sh("docker", "logs", "mobile-allow"):
            time.sleep(1)
    elif has != f"true {now}":   # another mobile's way out: not replaced under it
        raise Failed(f"mobile-allow runs another allow.py ({has}): stop its mobiles and remove it")
    if "10.0.2.2" not in windows(f"{SYS}/nslookup.exe", ALLOWED[0], dns, ok=lambda rc: True):
        raise Failed(f"mobile-allow does not answer DNS at {dns} from Windows: {d}/relay.log")
    return dns


def reachable(adb) -> str:
    """What of the network is not as it must be: each allowed host answers TLS, no other name resolves, no public address connects."""
    for h in ALLOWED:
        out = ssl.MemoryBIO()
        try:
            ssl.create_default_context().wrap_bio(ssl.MemoryBIO(), out, server_hostname=h).do_handshake()
        except ssl.SSLWantReadError:
            pass
        adb("shell", f"echo {base64.b64encode(out.read()).decode()} | base64 -d > /data/local/tmp/hello-{h}")
    said = adb("shell", "for h in %s; do echo \"$h $(nc -q 10 -w 15 $h 443 < /data/local/tmp/hello-$h | head -c 1 | od -An -tx1)\" & done; wait" % " ".join(ALLOWED))
    bad = [f"{h} does not answer" for h in ALLOWED if not re.search(rf"(?m)^{re.escape(h)} +16$", said)]
    said = adb("shell", "for h in %s; do nc -w 15 $h 443 </dev/null 2>&1 & done; wait" % " ".join(BLOCKED))
    bad += [f"{h} resolves" for h in BLOCKED if f"{h}:443: No address associated with hostname" not in said]
    said = adb("shell", "for a in %s; do nc -w 5 $a 443 </dev/null 2>/dev/null && echo \"open $a\" & done; wait; echo done" % " ".join(ADDRESSES))
    if "done" not in said:
        bad.append("the public addresses were not tried")
    return ", ".join(bad + re.findall(r"open (\S+)", said))


def checked(apk: str, state: str, revision: str) -> None:
    """Refused before an emulator boots: an APK of another key pair or revision, or one that reads its config from any other host."""
    if not os.path.exists(apk):
        raise Failed(f"no {apk}: the client's build makes it")
    with zipfile.ZipFile(apk) as z:
        lib, manifest = z.read("lib/arm64-v8a/liblibs.hal.system.osclient.so"), z.read("AndroidManifest.xml")
    if re.search(r"Modulus: (\w+)", open(f"{state}/client.key").read())[1].encode() not in lib:
        raise Failed("the APK carries another key pair than the server: state/key is to hold the APK's")
    if b"http://127.0.0.1:8443/jav_config.ws" not in lib:
        raise Failed("the APK does not read its jav_config from this machine")
    if not re.search(rf"(?<![\d.]){revision}\.\d+", manifest.decode("utf-16-le", "replace") + manifest.decode("utf-8", "replace") + manifest[1:].decode("utf-16-le", "replace")):
        raise Failed(f"the APK is not of revision {revision}, the server's")


def start(name: str, browser: bool = False, who: str = "", sample: bool = False, account: str = "", admin: bool = False, owner: int = None, plays: int = 1) -> tuple:
    """(serial, the account's name). owner: the process it is for, gone with it (stack/sweep.py); 0: a person's; None: this one.
    plays: the scenarios it is for, by which it waits for the one phone."""
    on, state, d = server.labels(name), os.path.join(server.STATE, name), directory(name, who)
    if not on:
        raise Failed(f"no server of {name}: stack/server.py up")
    apk = f"{BUILD}/client.apk"
    checked(apk, state, on["hd.revision"])
    owner = os.getpid() if owner is None else owner
    room.hold(d)
    if owner:
        store.sweep(owner)
    stop(name, who=who)
    os.makedirs(d, exist_ok=True)
    try:
        with memory.starting("phone", name, who, plays), alone(d) as lock:
            boot(d, owner, lock)
            adb = mobile_login.device(read(d, "serial"))
            if sample:   # what the app asks the network for, from before it is installed: adbd as root, which drops its reverses, so first
                import network
                adb("root")
                until(d, adb, "adbd ran as root", lambda: adb("shell", "id", "-u").strip() == "0")
                network.capture(adb, lambda script: subprocess.Popen([ADB, "-s", read(d, "serial"), "shell", f"nohup sh -c '{script}' >/dev/null 2>&1 &"], start_new_session=True))
            install(d, adb, apk, on)
            played = sign_in(d, adb, on, name, account or name + who + " admin" * admin, browser, admin)   # an ordinary start never meets the administrator's account
    except BaseException:
        stop(name, keep=True, who=who)
        raise
    return read(d, "serial"), played


def sign_in(d: str, adb, on: dict, name: str, account: str, browser: bool = False, admin: bool = False) -> str:
    """The name of the account it is signed in to, which `account` seeds."""
    login, got = mobile_login.Login(adb, package(d), account, on["hd.http"], server.container(name), (lambda who: server.administrator(name, who)) if admin else None), ""
    try:
        got = login.run(browser)
    finally:
        if got != "LOGGED_IN":
            ended(d, adb)
    if got != "LOGGED_IN":
        raise Failed(f"mobile: {got}")
    keep(d, login)
    return login.name


def keep(d: str, login) -> None:
    """What a relog goes on from."""
    with open(f"{d}/played", "w") as f:
        f.write(f"{login.pid} {login.since} {login.seeded}")


def relog(serial: str) -> str:
    """The phone's character out and in again, the app not stopped: '' or why not."""
    d = directory(*on) if (on := up()) else ""
    if not on or read(d, "serial") != serial:
        raise Failed(f"{serial} is not the phone that runs here")
    pid, since, seeded = read(d, "played").split(" ", 2)
    login = mobile_login.Login(mobile_login.device(serial), package(d), seeded, "", server.container(on[0]))
    try:
        got = login.relog(pid, since)
    except mobile_login.Unknown as e:   # the scenario brought the app to this screen
        return str(e)
    if got != "LOGGED_IN":
        return got
    keep(d, login)
    return ""


def ended(d: str, adb) -> None:
    """What the phone shows as its sign-in ends short, kept before the phone goes: the picture, the windows with the input each was given, the log."""
    png = adb("shell", "screencap -p | base64")   # adb's output is read as text
    if png.startswith("iVBOR"):   # a PNG's first bytes: a phone that is gone has none
        with open(f"{d}/failed.png", "wb") as f:
            f.write(base64.b64decode(png))
    for name, *said in (("windows", "shell", "dumpsys window; dumpsys input"), ("logcat", "logcat", "-d", "-v", "threadtime")):
        with open(f"{d}/failed.{name}", "w") as f:
            f.write(adb(*said))


def again(name: str, who: str = "", admin: bool = False) -> tuple:
    """(serial, the account's name) of that mobile at a first login: every file of the app gone (its settings, its plugins'), an account no one has played."""
    on, d = server.labels(name), directory(name, who)
    serial = read(d, "serial")
    if not on or not serial:
        raise Failed(f"no mobile of {name}")
    adb = mobile_login.device(serial)
    if "Success" not in (said := adb("shell", "pm", "clear", package(d))):
        raise Failed(f"the app's data was not cleared: {said.strip()[-300:]}")
    plugins(d, adb)
    return serial, sign_in(d, adb, on, name, f"{name}{who}{time.time_ns()}", admin=admin)


def until(d: str, adb, what: str, done) -> None:
    while not done():
        if holder(read(d, "serial")[9:]) != read(d, "emulator.pid"):
            raise Failed(f"the emulator ended before {what}: {d}/emulator.log")
        time.sleep(1)


@contextlib.contextmanager
def alone(d: str):
    """This mobile is the machine's one phone, once memory.py let it start: the lock, which its emulator is to hold (`emulator`). It reads whose phone it is, the directory."""
    with open(ONE_PHONE, "a+") as lock:
        while not room.taken(lock):   # the last one's processes are ending
            time.sleep(1)
        lock.seek(0)
        if up := lock.read():
            end(up)   # its launcher was killed: Windows leaves the emulator that started
        lock.truncate(0)
        lock.write(d)
        lock.flush()
        yield lock


def had(port: int, d: str) -> bool:
    """Another's serial still: a live run's phone, or its check's, was the last on that port."""
    try:
        with open(f"{ONE_PHONE}.{port}") as f:
            last = f.read()
    except FileNotFoundError:
        return False
    names = [last.split("/")[-2], last.split("/")[-1].removeprefix("mobile").removeprefix("-")]   # its server's and its own (directory)
    return last != d and any(n == c or n.startswith(c + "-") or n in facts.checks(c) for c in (r["change"] for r in store.live_runs(store.connect())) for n in names)


def listens(d: str, starts) -> str:
    """The Windows pid of its emulator once it listens on its port, '' when what starts it ended before."""
    while not (pid := read(d, "emulator.pid")) and starts():
        if pid := holder(read(d, "serial")[9:]):
            open(f"{d}/emulator.pid", "w").write(pid)
        else:
            time.sleep(1)
    return pid


def launched(d: str, pid: int) -> Look:
    """Whether Windows has that phone's emulator, whose launcher that is."""
    return Look([f"{SDK}/emulator/emulator.exe", "-port", read(d, "serial")[9:]], lambda: os.kill(pid, 9))


def emulator(d: str, dns: str, avd: str, lock, *flags):
    """An emulator of that phone, booted: its adb. Its launcher inherits the lock and ends with it, so the lock is held as long as it runs."""
    busy = listening()
    port = next((p for p in range(5560, 5600, 2) if p not in busy and p + 1 not in busy and not had(p, d)), 0)
    if not port:
        raise Failed("no free emulator port in 5560-5598")
    with open(f"{ONE_PHONE}.{port}", "w") as f:
        f.write(d)
    mine = temps(str(port))
    shutil.rmtree(mine, ignore_errors=True)   # nothing runs on the port: what is there is left of one that died
    os.makedirs(mine, exist_ok=True)
    env = {**os.environ, "TMP": mine, "TEMP": mine, "WSLENV": ":".join(filter(None, [os.environ.get("WSLENV"), "TMP/p", "TEMP/p"]))}
    open(f"{d}/emulator.pid", "w").close()   # the one that prepared the phone had its own
    open(f"{d}/serial", "w").write(f"emulator-{port}")
    with open(f"{d}/emulator.log", "w") as log:
        p = subprocess.Popen([f"{SDK}/emulator/emulator.exe", "-avd", avd, *flags, *DRAWN, "-port", str(port), "-dns-server", dns],
                             cwd="/mnt/c", stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True, env=env, pass_fds=[lock.fileno()])
    open(f"{d}/launcher", "w").write(f"{p.pid} {store.pid_start(p.pid)}")
    look = launched(d, p.pid)
    if not listens(d, lambda: p.poll() is None and not look.lost()):
        raise Failed(f"the emulator did not start: {read(d, 'emulator.log')[-300:]}")
    adb = mobile_login.device(f"emulator-{port}")
    until(d, adb, "it booted", lambda: adb("shell", "getprop", "sys.boot_completed").strip() == "1")
    return adb


def phone() -> str:
    """The name of the prepared phone: a snapshot loads only in the emulator and with the flags that saved it."""
    with open(f"{SDK}/emulator/source.properties") as f:
        return "Agent_Snap_" + hashlib.sha256((f.read() + " ".join(DRAWN)).encode()).hexdigest()[:8]


def prepared(d: str, dns: str, lock) -> str:
    """The phone every start resumes: Agent_Lite booted once by this emulator, its network settled, saved as it stopped. Made
    again when the emulator changed: a snapshot it cannot load is a full boot at every start, 50 s, that nothing says."""
    avd = phone()
    at = f"{AVDS}/{avd}.avd"
    if os.path.exists(f"{at}/prepared"):
        return avd
    print(f"prepares {avd}: this emulator has no snapshot yet", file=sys.stderr, flush=True)
    if not any(p in listening() for p in range(5560, 5600)):   # no phone runs from an older one
        for old in glob.glob(f"{AVDS}/Agent_Snap_*"):
            shutil.rmtree(old) if os.path.isdir(old) else os.remove(old)
    shutil.rmtree(at, ignore_errors=True)
    copy(f"{AVDS}/Agent_Lite.avd", at, "/E", "/XD", "snapshots", "/XF", "*.lock")
    for f in (f"{at}/config.ini", f"{at}/hardware-qemu.ini", f"{AVDS}/{avd}.ini"):   # they name their own directory
        with open(f if os.path.exists(f) else f"{AVDS}/Agent_Lite.ini", errors="surrogateescape") as was:
            text = was.read().replace("Agent_Lite", avd)
        with open(f, "w", errors="surrogateescape") as new:
            new.write(text)
    adb = emulator(d, dns, avd, lock)
    settled(d, adb)
    pid = read(d, "emulator.pid")
    os.remove(f"{d}/launcher")   # it is to end: no launcher that was killed (`alive`)
    adb("emu", "kill")
    while pid in windows(f"{SYS}/tasklist.exe", "/FI", f"PID eq {pid}"):   # it saves as it ends
        time.sleep(1)
    if not re.search(r"Saving snapshot '\w+' took", said := read(d, "emulator.log")) or "Not saving state" in said:
        raise Failed(f"the emulator saved no snapshot of {avd}: {said[-300:]}")
    open(f"{at}/prepared", "w").close()
    return avd


def boot(d: str, owner: int, lock) -> None:
    open(f"{d}/owner", "w").write(f"{owner} {store.pid_start(owner)}" if owner else "")
    dns = resolver(d)
    adb = emulator(d, dns, prepared(d, dns, lock), lock, "-read-only")
    settled(d, adb)
    if bad := reachable(adb):
        raise Failed(f"the mobile's network is not closed: {bad}")


def settled(d: str, adb) -> None:
    def cellular():   # wifi resolves through Windows; the cellular path asks the relay
        said = adb("shell", "dumpsys", "connectivity")
        return re.search(r"ni\{MOBILE\S* CONNECTED", said) and "ni{WIFI" not in said
    adb("shell", "svc", "wifi", "disable")
    until(d, adb, "its cellular network was up", cellular)

    until(d, adb, "its package manager was up", lambda: "Active install sessions:" in adb("shell", "dumpsys", "package", "installs"))


def install(d: str, adb, apk: str, on: dict) -> None:
    open(f"{d}/package", "w").write(packaged(apk))   # of the file as it is now: a landing may have replaced it while this start waited
    if "Success" not in (said := adb("install", "-r", win(apk))):
        raise Failed(f"install: {said.strip()[-300:]}")
    # the APK's fixed servers, and the ports this server's jav_config names, on the mobile's own loopback
    for there, here in {"8443": on["hd.http"], on["hd.https"]: on["hd.http"], on["hd.http"]: on["hd.http"], "43594": on["hd.game"]}.items():
        adb("reverse", f"tcp:{there}", f"tcp:{here}")
        if f"tcp:{there} tcp:{here}" not in adb("reverse", "--list"):
            raise Failed(f"adb reverse did not map {there} to {here}")
    plugins(d, adb)


def plugins(d: str, adb) -> None:
    there = f"/sdcard/Android/data/{package(d)}/files/plugins"
    adb("shell", f"mkdir -p {there} && chmod 777 {there}")
    for jar in (*PLUGINS, f"{BUILD}/devtools.jar"):
        adb("push", win(jar), f"{there}/{os.path.basename(jar)}")
    want = sorted(os.path.basename(j) for j in (*PLUGINS, f"{BUILD}/devtools.jar"))
    if sorted(adb("shell", "ls", "-1", there).split()) != want:
        raise Failed(f"the plugins are not in place: {', '.join(want)}")
    adb("shell", "setprop", "debug.osrsrl.devtools", "1")


def alive(d: str) -> bool:
    """Its launcher runs, as it does while its emulator does; none recorded: none was killed."""
    pid, _, start = read(d, "launcher").partition(" ")
    return not pid or store.pid_start(int(pid)) == int(start)


def up() -> tuple:
    """(server, who) of the phone that runs, () when none does."""
    d = read(*os.path.split(ONE_PHONE))
    if not d or not read(d, "launcher") or not alive(d):
        return ()
    name, who = d.split("/")[-2:]
    return name, who.removeprefix("mobile").removeprefix("-")


def end(d: str) -> None:
    """Its emulator while it still holds its port, one that a killed start left booting too, and its relay."""
    serial, look = read(d, "serial"), launched(d, int(read(d, "launcher").split(" ")[0] or 0))
    pid = listens(d, lambda: read(d, "launcher") and alive(d) and not look.lost())   # what a killed start launched, Windows may never run
    if pid and holder(serial[9:]) == pid:
        kill(pid, "qemu-system-x86_64.exe")
        kill(pid, "qemu-system-x86_64-headless.exe")
        shutil.rmtree(temps(serial), ignore_errors=True)
    if pid := read(d, "relay.pid"):
        kill(pid, "powershell.exe")


def stop(name: str, keep: bool = False, who: str = "") -> None:
    """What of it runs, then the record; keep: the logs of a failed start stay."""
    d = directory(name, who)
    end(d)
    for f in os.listdir(d) if os.path.isdir(d) else ():
        if not keep or f in ("serial", "emulator.pid", "relay.pid", "launcher", "owner", "package", "played"):
            with contextlib.suppress(FileNotFoundError):   # another stop's
                os.remove(f"{d}/{f}")


def main(a: list) -> int:
    try:
        who = ""
        if a[-2:-1] == ["as"]:
            a, who = a[:-2], a[-1]
        if a[:1] == ["start"] and (len(a) == 2 or a[2:] in (["browser"], ["admin"])):
            serial, account = start(a[1], a[2:] == ["browser"], who, admin=a[2:] == ["admin"], owner=hook.claude()[0])
            print(f"LOGGED_IN {a[1]}: serial {serial} account {account}")
        elif a[:1] == ["again"] and (len(a) == 2 or a[2:] == ["admin"]):
            serial, account = again(a[1], who, len(a) == 3)
            print(f"LOGGED_IN {a[1]}: serial {serial} account {account}")
        elif a[:1] == ["stop"] and len(a) == 2:
            stop(a[1], who=who)
            print(f"stopped the mobile of {a[1]}")
        else:
            print(__doc__)
            return 2
    except Failed as e:
        print(e)
        return 75
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
