#!/usr/bin/env python3
"""The mobile of a test server (docs/ARCHITECTURE.md "Stack"): our APK on an Android emulator, on Windows through WSL interop.

  stack/mobile.py start <name> [browser] [as <who>]   an emulator on server-of-<name>, logged in; prints its adb serial. browser: signed
                                           in at Central's form (a change that touches sign-in), not seeded. as: one more mobile on that
                                           server, with an account of its own; CLIENT_BUILD: the directory of the client.apk and devtools.jar it runs
  stack/mobile.py stop <name> [as <who>]   gone
What runs is state/stack/<name>/mobile[-<who>]/: serial, emulator.pid and relay.pid (Windows'), their logs. The emulator starts from the
prepared Agent_Lite read-only, so nothing of a run stays on it. Its only resolver and way out are stack/allow.py; the app is not
installed before every other host was seen to be out of reach.
"""
import base64
import fcntl
import hashlib
import os
import re
import ssl
import subprocess
import sys
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mobile_login  # noqa: E402
import server  # noqa: E402
from server import Failed, sh  # noqa: E402

SYS = os.environ.get("WINDOWS_SYSTEM32", "/mnt/c/Windows/System32")
SDK = os.environ.get("ANDROID_SDK", "/mnt/c/Users/Alex/AppData/Local/Android/Sdk")
ADB, PS = f"{SDK}/platform-tools/adb.exe", f"{SYS}/WindowsPowerShell/v1.0/powershell.exe"
ROOT = os.path.dirname(HERE)
BUILD = os.environ.get("CLIENT_BUILD", os.path.join(ROOT, "state", "client"))   # the live client's: client.apk, devtools.jar
PLUGINS = [os.path.expanduser(f"~/RuneLight/re/host/plugins/{p}.jar") for p in ("grounditems", "opponentinfo", "quest-helper")]
ONE_BOOT = os.path.expanduser("~/RuneHarness/state/emulator-port.lock")   # one at a time on this machine, whichever harness boots
PKG = "com.jagex.oldscape.android"
FILES = f"/sdcard/Android/data/{PKG}/files/plugins"
ALLOWED = ("api.runelite.net", "static.runelite.net")   # stack/allow.py's
BLOCKED = ("legal.jagex.com auth.jagex.com oldschool.runescape.com www.runescape.com sdk.iad-01.braze.com cdn.cookielaw.org app-measurement.com "
           "firebaseinstallations.googleapis.com sdk-api-v1.singular.net google.com connectivitycheck.gstatic.com").split()
ADDRESSES = "8.8.8.8 1.1.1.1 142.250.80.46 104.26.8.233".split()   # Google DNS, Cloudflare DNS, google.com, runelite.net


def win(path: str) -> str:
    return sh("wslpath", "-w", path)


def windows(*a, ok=lambda rc: rc == 0) -> str:
    """A Windows program's output. A loaded host's interop can end a launch before Windows runs it (UtilAcceptVsock): asked again."""
    while True:
        r = subprocess.run(a, capture_output=True, text=True, errors="replace", stdin=subprocess.DEVNULL)
        if "UtilAcceptVsock" not in r.stderr:
            break
        time.sleep(1)
    if not ok(r.returncode):
        raise Failed(f"{os.path.basename(a[0])}: {(r.stderr.strip() or r.stdout.strip())[-300:]}")
    return r.stdout.replace("\r", "")


def listening() -> set:
    return {int(m) for m in re.findall(r":(\d+)\s+\S+\s+LISTENING", windows(f"{SYS}/netstat.exe", "-ano", "-p", "TCP"))}


def directory(name: str, who: str = "") -> str:
    return os.path.join(server.STATE, name, f"mobile-{who}" if who else "mobile")


def read(d: str, name: str) -> str:
    try:
        return open(f"{d}/{name}").read().strip()
    except OSError:
        return ""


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
    code = base64.b64encode(open(f"{HERE}/allow-relay.ps1").read().encode("utf-16-le")).decode()
    log = open(f"{d}/relay.log", "w")
    p = subprocess.Popen([PS, "-NoProfile", "-NonInteractive", "-EncodedCommand", code], cwd="/mnt/c", stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                         start_new_session=True, env={**os.environ, "ALLOW_DNS": dns, "WSLENV": ":".join(filter(None, [os.environ.get("WSLENV"), "ALLOW_DNS"]))})
    while "listening" not in read(d, "relay.log"):
        if p.poll() is not None:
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


def start(name: str, browser: bool = False, who: str = "", sample: bool = False) -> str:
    on, state, d = server.labels(name), os.path.join(server.STATE, name), directory(name, who)
    if not on:
        raise Failed(f"no server of {name}: stack/server.py up")
    apk = f"{BUILD}/client.apk"
    checked(apk, state, on["hd.revision"])
    stop(name, who=who)
    os.makedirs(d, exist_ok=True)
    try:
        boot(d)
        adb = mobile_login.device(read(d, "serial"))
        if sample:   # what the app asks the network for, from before it is installed: adbd as root, which drops its reverses, so first
            import network
            adb("root")
            until(d, adb, "adbd ran as root", lambda: adb("shell", "id", "-u").strip() == "0")
            network.capture(adb, lambda script: subprocess.Popen([ADB, "-s", read(d, "serial"), "shell", f"nohup sh -c '{script}' >/dev/null 2>&1 &"], start_new_session=True))
        install(adb, apk, on)
        login = mobile_login.Login(adb, name + who, on["hd.http"], server.container(name))
        got = login.run(browser)
        if got != "LOGGED_IN":
            open(f"{d}/failed.logcat", "w").write(adb("logcat", "-d", "-v", "threadtime"))
            raise Failed(f"mobile: {got}")
    except BaseException:
        stop(name, keep=True, who=who)
        raise
    return read(d, "serial")


def until(d: str, adb, what: str, done) -> None:
    while not done():
        if holder(read(d, "serial")[9:]) != read(d, "emulator.pid"):
            raise Failed(f"the emulator ended before {what}: {d}/emulator.log")
        time.sleep(1)


def boot(d: str) -> None:
    with open(ONE_BOOT, "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        need = int(re.search(r"(?m)^hw.ramSize=(\d+)", open(f"{HERE}/Agent_Lite.ini").read())[1]) * 1024
        while int(windows(PS, "-NoProfile", "-NonInteractive", "-Command", "(Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory").strip() or 0) < need:
            time.sleep(5)   # an emulator booted into too little memory pages out the servers in WSL
        dns, busy = resolver(d), listening()
        port = next((p for p in range(5560, 5600, 2) if p not in busy and p + 1 not in busy), 0)
        if not port:
            raise Failed("no free emulator port in 5560-5598")
        with open(f"{d}/emulator.log", "w") as log:   # GuestAngle: the game draws a black scene on the emulator's own GLES above API 35
            p = subprocess.Popen([f"{SDK}/emulator/emulator.exe", "-avd", "Agent_Lite", "-read-only", "-lowram", "-no-boot-anim", "-gpu", "host", "-feature", "GuestAngle",
                                  "-port", str(port), "-dns-server", dns], cwd="/mnt/c", stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
        while not (pid := holder(str(port))):
            if p.poll() is not None:
                raise Failed(f"the emulator did not start: {read(d, 'emulator.log')[-300:]}")
            time.sleep(1)
        open(f"{d}/emulator.pid", "w").write(pid)
        open(f"{d}/serial", "w").write(f"emulator-{port}")
        adb = mobile_login.device(f"emulator-{port}")
        until(d, adb, "it booted", lambda: adb("shell", "getprop", "sys.boot_completed").strip() == "1")

    def cellular():   # wifi resolves through Windows; the cellular path asks the relay
        said = adb("shell", "dumpsys", "connectivity")
        return re.search(r"ni\{MOBILE\S* CONNECTED", said) and "ni{WIFI" not in said
    adb("shell", "svc", "wifi", "disable")
    until(d, adb, "its cellular network was up", cellular)
    if bad := reachable(adb):
        raise Failed(f"the mobile's network is not closed: {bad}")

    def idle():   # an install while another of the app is pending fails
        said = re.sub(r"\s", "", adb("shell", "dumpsys package | sed -n '/^Active install sessions:/,/^Finalized install sessions:/p;/^Legacy install sessions:/,+1p'"))
        return said.startswith("Activeinstallsessions:") and PKG not in said
    until(d, adb, "its package manager was up", idle)


def install(adb, apk: str, on: dict) -> None:
    adb("uninstall", PKG)
    if "Success" not in (said := adb("install", "-r", win(apk))):
        raise Failed(f"install: {said.strip()[-300:]}")
    # the APK's fixed servers, and the ports this server's jav_config names, on the mobile's own loopback
    for there, here in {"8443": on["hd.http"], on["hd.https"]: on["hd.http"], on["hd.http"]: on["hd.http"], "43594": on["hd.game"]}.items():
        adb("reverse", f"tcp:{there}", f"tcp:{here}")
        if f"tcp:{there} tcp:{here}" not in adb("reverse", "--list"):
            raise Failed(f"adb reverse did not map {there} to {here}")
    adb("shell", f"mkdir -p {FILES} && chmod 777 {FILES}")
    for jar in (*PLUGINS, f"{BUILD}/devtools.jar"):
        adb("push", win(jar), f"{FILES}/{os.path.basename(jar)}")
    want = sorted(os.path.basename(j) for j in (*PLUGINS, f"{BUILD}/devtools.jar"))
    if sorted(adb("shell", "ls", "-1", FILES).split()) != want:
        raise Failed(f"the plugins are not in place: {', '.join(want)}")
    adb("shell", "setprop", "debug.osrsrl.devtools", "1")


def stop(name: str, keep: bool = False, who: str = "") -> None:
    """Its emulator while it still holds its port, its relay, then the record; keep: the logs of a failed start stay."""
    d = directory(name, who)
    serial, pid = read(d, "serial"), read(d, "emulator.pid")
    if pid and holder(serial[9:]) == pid:
        kill(pid, "qemu-system-x86_64.exe")
        kill(pid, "qemu-system-x86_64-headless.exe")
    if pid := read(d, "relay.pid"):
        kill(pid, "powershell.exe")
    for f in os.listdir(d) if os.path.isdir(d) else ():
        if not keep or f in ("serial", "emulator.pid", "relay.pid"):
            os.remove(f"{d}/{f}")


def main(a: list) -> int:
    try:
        who = ""
        if a[-2:-1] == ["as"]:
            a, who = a[:-2], a[-1]
        if a[:1] == ["start"] and (len(a) == 2 or a[2:] == ["browser"]):
            print(f"LOGGED_IN {a[1]}: serial {start(a[1], len(a) == 3, who)}")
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
