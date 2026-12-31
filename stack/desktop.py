#!/usr/bin/env python3
"""The desktops of a test server (docs/ARCHITECTURE.md "Stack"): RuneLite through RSProx, on Windows through WSL interop.

  stack/desktop.py start <name> [admin] [as <change>] [for <pid>]   one more desktop on server-of-<name>, signed in and logged in; prints its
                                          port, <devtools port>-<key>, which names it in every call: no other caller has the key.
                                          for: gone with that process too; a script gives its own ($$), so that one killed leaves none
  stack/desktop.py again <name> <port> [admin]   that desktop at a first login again, its character a new one; prints the port,
                                          another desktop's when this one keeps something of its own
  stack/desktop.py stop <name> [as <change>]   every desktop of that server, or that change's alone, gone
A desktop is one directory, DESKTOP_DIR/run/<N>, claimed by its mkdir and holding all that is known of it: owner (its server, the
process it is for, the change it was started as and the process given by `for`: stack/sweep.py removes it once one of them has ended), guard (the digest of the
key its devtools endpoint requires), first (what it showed at its first login), launch.log, its own home. Its JVMs carry
-Dosrstest.marker=osrs-test-run<N>; nothing without that marker is ever stopped, so never the user's own RuneLite.
"""
import glob
import hashlib
import json
import os
import re
import secrets
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import desktop_login  # noqa: E402
import memory  # noqa: E402
import server  # noqa: E402
import hook  # noqa: E402
import room  # noqa: E402
import store  # noqa: E402
from server import Failed, sh  # noqa: E402

DESK = os.environ.get("DESKTOP_DIR", "/mnt/c/osrs-test")
PATCHED = "*-patched.jar"   # RSProx patches RuneLite's jars anew at each start, under a new name: kept, the template would grow by them and every start copy them all
LOOK = 150   # seconds a program has to say what it knows of a desktop that does not answer: reading a JVM's stacks takes 45
SYS = os.environ.get("WINDOWS_SYSTEM32", "/mnt/c/Windows/System32")
RSPROX = "95bc1dd55ec2b14d59bc913b72c7b5e1edd03fe2"   # blurite/rsprox: it has an osrs-<rev> module for every revision below
RUNELITE = {   # client revision -> static.runelite.net commit (archive.rsprox.net/runelite/index.json): RSProx maps none for ours
    "241": "e617bef1a7f5c39fbe8768994d27d638941efd5d", "242": "b4dab8e7cfdef726c45d2772d60d8a633d397361", "243": "3607010f98483ce274c7314324b2243233726bf2"}

JAGEX = ("oldschool.runescape.com", "oldschool.config.runescape.com", "secure.runescape.com", "auth.runescape.com", "services.runescape.com",
         "www.runescape.com", "www.jagex.com", "auth.jagex.com", "account.jagex.com")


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


def marked(n: str) -> list:
    """The Windows pids of desktop n's JVMs."""
    return [x.split()[0] for x in windows(f"{DESK}/jdk/bin/jps.exe", "-v").splitlines() if f"-Dosrstest.marker=osrs-test-run{n}" in x.split()]


def foreign(n: str) -> list:
    """The connections of desktop n's JVMs to an address a Jagex host has."""
    theirs = set()
    for host in JAGEX:
        try:
            theirs |= {x[4][0] for x in socket.getaddrinfo(host, 443, socket.AF_INET)}
        except socket.gaierror:
            pass   # a name with no address has nothing to connect to
    pids = marked(n)
    rows = [x.split() for x in windows(f"{SYS}/netstat.exe", "-ano", "-p", "TCP").splitlines()]
    return sorted({r[2] for r in rows if len(r) == 5 and r[4] in pids and r[2].rsplit(":", 1)[0] in theirs})


def copy(src: str, dst: str, *flags) -> None:   # robocopy: below 8 is success
    windows(f"{SYS}/robocopy.exe", win(src), win(dst), *flags, "/MT:16", "/NFL", "/NDL", "/NJH", "/NJS", "/NP", ok=lambda rc: rc < 8)


def proxy_base() -> int:
    """The least RSProx port skip whose 51 desktops' ports (43600 and 43701 up) avoid what Windows or WSL reserves: a bind there fails."""
    taken = [tuple(map(int, open("/proc/sys/net/ipv4/ip_local_port_range").read().split()))]
    taken += [(int(a), int(b)) for a, b in re.findall(r"(?m)^\s*(\d+)\s+(\d+)", windows(f"{SYS}/netsh.exe", "interface", "ipv4", "show", "excludedportrange", "protocol=tcp"))]
    for skip in range(65535 - 43751):
        if not any(lo <= 43751 + skip and hi >= 43600 + skip for lo, hi in taken):
            return skip
    raise Failed("no RSProx ports outside the reserved ranges")


def compiled() -> tuple:
    """The class path of the launcher and the transcriber, and the endpoint's owner check, each built once per source into the template."""
    if not (os.path.exists(f"{DESK}/jdk/bin/java.exe") and os.path.isdir(f"{DESK}/rsprox/lib-{RSPROX[:12]}")):
        sh("bash", f"{HERE}/desktop_template.sh", DESK, RSPROX)
    lib, javac = win(f"{DESK}/rsprox/lib-{RSPROX[:12]}"), f"{DESK}/jdk/bin/javac.exe"
    made = []
    for kind, *sources in ("launcher", "OsrsTestLauncher.java", "Transcriber.java"), ("owner", "DevtoolsOwner.java"):
        text = "".join(open(f"{HERE}/{x}").read() for x in sources)
        out = f"{DESK}/rsprox/{kind}-{hashlib.sha1((text + RSPROX).encode()).hexdigest()[:12]}"
        if not os.path.isdir(out):
            tmp = f"{out}.{os.getpid()}"
            os.makedirs(f"{tmp}/c")
            if kind == "launcher":
                windows(javac, "-nowarn", "-cp", f"{lib}\\*", "-d", win(f"{tmp}/c"), *(win(f"{HERE}/{x}") for x in sources))
            else:
                windows(javac, "-nowarn", "--add-exports", "jdk.httpserver/sun.net.httpserver=ALL-UNNAMED", "--add-exports",
                        "java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED", "-d", win(f"{tmp}/c"), *(win(f"{HERE}/{x}") for x in sources))
                open(f"{tmp}/m", "w").write("Premain-Class: DevtoolsOwner\nCan-Retransform-Classes: true\n")
                windows(f"{DESK}/jdk/bin/jar.exe", "cfm", win(tmp) + "\\owner.jar", win(f"{tmp}/m"), "-C", win(f"{tmp}/c"), ".")
            try:
                os.rename(tmp, out)
            except OSError:   # another start placed it first
                shutil.rmtree(tmp)
        made.append(out)
    return f"{win(made[0])}\\c;{lib}\\*", f"{win(made[1])}\\owner.jar"


def plugin() -> str:
    """OpenRune-Developer-Tools as the live client's build leaves it."""
    jar = os.environ.get("DEVTOOLS_JAR") or os.path.join(os.path.dirname(HERE), "state", "client", "devtools-desktop.jar")
    if not os.path.exists(jar):
        raise Failed(f"no devtools plugin {jar}: the client's build makes it")
    return jar


def sign_in(d: str, https: str, account: str) -> tuple:
    """(session, character) from Central's sign-in as the client's launcher makes it; the first sign-in registers the account."""
    base, trust = f"https://127.0.0.1:{https}", ssl.create_default_context(cafile=f"{d}/token/tls.pem")

    class Stay(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a):
            return None
    opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=trust), Stay)

    def ask(path, form=None, body=None, **headers):
        data = urllib.parse.urlencode(form).encode() if form else json.dumps(body).encode() if body else None
        if body:
            headers["Content-Type"] = "application/json"
        try:
            return opener.open(urllib.request.Request(base + path, data, headers))
        except urllib.error.HTTPError as e:
            if e.code in (302, 303):
                return e
            raise Failed(f"sign-in {path}: {e.code} {e.read()[:200]!r}")
    to = ask("/oauth2/auth", {"username": account, "password": account, "redirect_uri": "http://127.0.0.1/cb", "state": "up", "client_id": "harness"}).headers["Location"]
    code = urllib.parse.parse_qs(urllib.parse.urlsplit(to).query)["code"][0]
    token = json.load(ask("/oauth2/token", {"grant_type": "authorization_code", "code": code, "client_id": "harness"}))["id_token"]
    session = json.load(ask("/game-session/v1/sessions", body={"idToken": token}))["sessionId"]
    return session, str(json.load(ask("/game-session/v1/accounts", Authorization=f"Bearer {session}"))[0]["accountId"])


def every() -> list:
    """(N, its server, the change it was started as or '', "<pid> <start tick>" of the process it is for or '', the same of the one given by `for`)
    of each desktop. The process it is for is '' for a person's, and for the older record, "<pid>-<ns>": that pid was its start command's, which says nothing once it has ended."""
    out = []
    for n in sorted(filter(str.isdecimal, os.listdir(f"{DESK}/run") if os.path.isdir(f"{DESK}/run") else []), key=int):   # another name is no desktop's
        try:
            with open(f"{DESK}/run/{n}/owner") as f:
                name, pid, start, who, script, since, *_ = [*f.read().split(" "), "", "", "", "", ""]
        except FileNotFoundError:   # being claimed, or gone meanwhile
            continue
        except OSError as e:   # one passed over would outlive its server
            raise Failed(f"desktop {n}: whose it is cannot be read: {e}")
        if name:   # else its claim is being written
            out.append((n, name.removeprefix("v10:"), who, f"{pid} {start}" if start and pid != "0" else "", f"{script} {since}".strip()))
    return out


def mine(name: str, who: str = "") -> list:
    """(N, directory) of each desktop of that server; who: of that change alone."""
    return [(n, f"{DESK}/run/{n}") for n, its, by, *_ in every() if its == name and who in ("", by)]


def claim(name: str, who: str, owner: str, script: str) -> tuple:
    """owner, script: "<pid> <start tick>" as `every` gives them, or ''."""
    os.makedirs(f"{DESK}/run", exist_ok=True)
    busy = listening()
    for n in range(1, 52):
        if 7779 + n not in busy:
            try:
                os.mkdir(f"{DESK}/run/{n}")
            except FileExistsError:
                continue
            open(f"{DESK}/run/{n}/owner", "w").write(f"v10:{name} {owner or '0 0'} {who} {script}".strip())
            return str(n), f"{DESK}/run/{n}"
    raise Failed("no free desktop instance")


def account_of(name: str, n: str, admin: bool) -> str:
    """An ordinary start never meets the administrator's account, which the desktop of that number before it may have had."""
    return f"h{int(hashlib.sha1((name + ' admin' * admin).encode()).hexdigest(), 16) % 10**9:09d}{n}"   # a login name takes 12; digits only: letters of a hash can spell a word Central's list refuses (a55)


def start(name: str, admin: bool = False, who: str = "", script: str = "") -> tuple:
    """Once Windows has the memory for it. It is for the process its server is for; on a server that is for none, a deployed one, for the session that starts it.
    script: "<pid> <start tick>" of a process whose end alone is enough for it to go."""
    with memory.starting("desktop", name, who):
        return started(name, admin, who, script)


def started(name: str, admin: bool, who: str, script: str) -> tuple:
    on, state = server.labels(name), os.path.join(server.STATE, name)
    if not on:
        raise Failed(f"no server of {name}: stack/server.py up")
    rev = on["hd.revision"]
    if rev not in RUNELITE:
        raise Failed(f"no RuneLite for client revision {rev}: add its commit to RUNELITE in stack/desktop.py")
    classpath, agent = compiled()
    owner, session = on.get("hd.owner", ""), hook.claude()[0]
    if not owner and session:
        owner = f"{session} {store.pid_start(session)}"
        store.sweep(session)
    if script:
        store.sweep(int(script.split()[0]))
    n, d = claim(name, who, owner, script)
    try:
        account = account_of(name, n, admin)
        open(f"{d}/account", "w").write(account)
        session, character = sign_in(state, on["hd.https"], account)
        if admin:   # read at the login
            server.sql(name, f"update accounts set rights = 'ADMINISTRATOR' where lower(account_name) = '{account}'")
        port = f"{7779 + int(n)}-{secrets.token_hex(4)}"
        launch(name, n, d, port, state, on, classpath, agent, account, session, character)
        got = desktop_login.act(port, "login")
        if got != "LOGGED_IN":
            raise Failed(f"desktop {n}: {got}")
        if bad := foreign(n):
            raise Failed(f"desktop {n} is connected to Jagex ({', '.join(bad)}): stopped")
        open(f"{d}/first", "w").write(json.dumps(desktop_login.seen(port)))
    except BaseException:
        shutil.copy(f"{d}/launch.log", f"{state}/failed-desktop.log") if os.path.exists(f"{d}/launch.log") else None
        remove(n, d)
        raise
    return port, account


# A character is all the server keeps of a player (its save, name, friends); the account keeps its sign-in and rights. The
# save of a logout is written after the client is at its login screen: until then there is nothing to remove.
FORGET = """delete from account_characters c using accounts a, main.character_progress p where c.account_id = a.id and p.character_id = c.id
 and lower(a.account_name) = '{}' and p.last_logout is not null returning c.id"""


def again(name: str, port: str, admin: bool = False) -> tuple:
    """That desktop as at its first login: logged out, its character gone, logged in to a new one. One that then does not show
    what it showed at first (a setting the client keeps, as the window mode) ends, its recordings kept, and another starts."""
    n = str(desktop_login.split(port)[0] - 7779)
    d = f"{DESK}/run/{n}"
    who, script = next(((by, script) for m, its, by, _, script in every() if (m, its) == (n, name)), (None, ""))
    if who is None or not desktop_login.there(port):
        raise Failed(f"no desktop of {name} on {port}")
    account = open(f"{d}/account").read()
    got = desktop_login.act(port, "logout")
    if got == "LOGIN_SCREEN":
        while not server.sql(name, FORGET.format(account)):
            time.sleep(1)
        got = desktop_login.act(port, "login")
    if got == "LOGGED_IN":
        first = json.load(open(f"{d}/first"))
        try:
            desktop_login.call(port, "set_camera", **first["camera"])
            now = desktop_login.seen(port, first)
            if now == first:
                return port, account
            got = ", ".join(f"{k} {now[k]}, first {first[k]}" for k in first if now[k] != first[k])
        except (OSError, desktop_login.Refused, desktop_login.Gone) as e:
            got = str(e)
    print(f"desktop {n} is not as at its first login ({got}): another starts", file=sys.stderr)
    end(n)
    return start(name, admin, who, script)


def launch(name, n, d, named, state, on, classpath, agent, account, session, character) -> None:
    """The desktop's JVMs, until its devtools endpoint listens."""
    home, port, w = f"{d}/home", 7779 + int(n), win(d)
    copy(f"{DESK}/home", home, "/E", "/XD", "screenshots", "logs", "/XF", "main_file_cache.*", PATCHED)
    cache = f"{home}/.rlcustom/jagexcache/oldschool/LIVE"   # the disk cache is the server's own: a login fetches no group over JS5
    with tempfile.TemporaryDirectory(dir=state) as t:   # Windows writes it: a large write to /mnt/c from here fails (ENOMEM) once memory is fragmented
        sh("docker", "cp", f"{server.container(name)}:/app/.data/cache/LIVE/.", t)
        copy(t, cache, "/E")
    settings = [f"{home}/.rlcustom/settings.properties"]
    if os.path.isdir(f"{home}/.rlcustom/profiles2"):
        settings += [e.path for e in os.scandir(f"{home}/.rlcustom/profiles2") if e.name.endswith(".properties")]
    for f in settings:
        text = open(f, errors="surrogateescape").read()
        open(f, "w", errors="surrogateescape").write(re.sub(r"(?m)^openrunedevtools\.port=.*$", f"openrunedevtools.port={port}", text))
    os.makedirs(f"{home}/.rlcustom/sideloaded-plugins", exist_ok=True)
    shutil.copyfile(plugin(), f"{home}/.rlcustom/sideloaded-plugins/OpenRune-Developer-Tools.jar")
    modulus = re.search(r"Modulus: (\w+)", open(f"{state}/client.key").read())[1]
    target = f"OpenRune Test - {name}"
    os.makedirs(f"{home}/.rsprox", exist_ok=True)
    open(f"{home}/.rsprox/proxy-targets.yaml", "w").write(   # upstream README's Client Setup entry, with this server's game port
        f"config:\n  - id: 1\n    name: {target}\n    jav_config_url: https://127.0.0.1:{on['hd.https']}/jav_config.ws\n    varp_count: 15000\n"
        f"    revision: {on['hd.revision']}\n    modulus: {modulus}\n    game_server_port: {on['hd.game']}\n"
        f"    runelite_bootstrap_commithash: {RUNELITE[on['hd.revision']]}\n    binary_folder: openrune-qa\n")
    open(f"{d}/guard", "w").write(desktop_login.digest(desktop_login.split(named)[1]))   # whoever reads it here, by the port, cannot call with it
    shutil.copyfile(f"{DESK}/jdk/lib/security/cacerts", f"{home}/trust.p12")   # the JDK's CAs and this server's certificate
    shutil.copyfile(f"{state}/token/tls.pem", f"{home}/tls.pem")
    windows(f"{DESK}/jdk/bin/keytool.exe", "-importcert", "-noprompt", "-alias", "harness", "-storepass", "changeit", "-keystore", f"{w}\\home\\trust.p12", "-file", f"{w}\\home\\tls.pem")
    marker = f"-Dosrstest.marker=osrs-test-run{n}"
    env = {**os.environ, "JX_SESSION_ID": session, "JX_CHARACTER_ID": character, "JX_DISPLAY_NAME": account,
           "WSLENV": ":".join(filter(None, [os.environ.get("WSLENV"), "JAVA_TOOL_OPTIONS:JX_SESSION_ID:JX_CHARACTER_ID:JX_DISPLAY_NAME"])),
           "JAVA_TOOL_OPTIONS": " ".join([
               f"-Duser.home={w}\\home", marker, f"-javaagent:{agent}", "-Dcom.sun.net.httpserver.HttpServerProvider=DevtoolsOwner",
               "--add-exports=jdk.httpserver/sun.net.httpserver=ALL-UNNAMED", f"-Dosrstest.devtools={port}:{w}\\guard",
               f"-Dosrstest.refusals={w}\\refused-urls.log", f"-Djavax.net.ssl.trustStore={w}\\home\\trust.p12", "-Djavax.net.ssl.trustStorePassword=changeit"])}
    log = f"{d}/launch.log"
    argv = [f"{DESK}/jdk/bin/java.exe", marker, f"-Dosrstest.portskip={proxy_base() + int(n) - 1}", f"-Dosrstest.target={target}", "-Dosrstest.token=true",
            f"-Dosrstest.revision={on['hd.revision']}", "-cp", classpath, "OsrsTestLauncher"]
    p = None
    while port not in listening():
        text = open(log, errors="replace").read() if p else ""
        if p and p.poll() is not None:
            if "UtilAcceptVsock" not in text or len(text.strip().splitlines()) > 1:
                raise Failed(f"desktop {n} exited: {next((x for x in text.splitlines() if 'REFUSING' in x or 'Exception' in x), text[-300:])}")
            p = None   # the interop ended the launch before Windows ran it
        if "ERROR" in text and (m := re.search(r"ERROR.*Launcher\.main:.*\n?.*", text)):   # its error dialog keeps the JVM alive
            raise Failed(f"desktop {n}: the RuneLite launcher failed: {m[0][:300]}")
        client = f"{home}/.runelite/logs/client.log"
        if os.path.exists(client) and (m := re.search(rf"Failed to start MCP server on port {port}.*\n?.*", open(client, errors="replace").read())):
            raise Failed(f"desktop {n}: {m[0][:300]}")
        if p is None:
            with open(log, "w") as out:
                p = subprocess.Popen(argv, cwd=d, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, start_new_session=True)
        time.sleep(2)
    keep(home)


def keep(home: str) -> None:
    """What this start downloaded and verified, kept in the template: the next one downloads nothing."""
    for x, how in (".rsprox/runelite-launcher", "/MIR"), (".runelite/repository2", "/E"):
        if os.path.isdir(f"{home}/{x}"):
            os.makedirs(f"{DESK}/home/{x}", exist_ok=True)
            copy(f"{home}/{x}", f"{DESK}/home/{x}", how, "/XF", PATCHED)


def unanswered(name: str, why: str) -> str:
    """The folder that keeps what tells why a desktop of that server did not answer, read while they still run: `why`, this side's
    sockets, processes and kernel log, Windows' free memory and sockets, and of each desktop its JVMs' stacks and its logs. Each
    program is given LOOK s: what does not answer says that in its file, and is itself a fact about the host or the JVM."""
    top = os.path.join(store.STATE, "unanswered", f"{name}-{time.strftime('%m%d-%H%M%S')}")
    os.makedirs(top)

    def look(to, *a):
        try:
            r = subprocess.run(a, capture_output=True, text=True, errors="replace", stdin=subprocess.DEVNULL, timeout=LOOK)
            text = r.stdout + r.stderr
        except (OSError, subprocess.TimeoutExpired) as e:
            text = f"{os.path.basename(a[0])}: {e}\n"
        with open(os.path.join(top, to), "w") as f:
            f.write(text)
        return text
    with open(f"{top}/why", "w") as f:
        f.write(why + "\n")
    look("sockets", "ss", "-tnpoi")   # first: what the unanswered call waits for
    look("windows-memory", f"{SYS}/WindowsPowerShell/v1.0/powershell.exe", "-NoProfile", "-c",
         "Get-CimInstance Win32_OperatingSystem | fl FreePhysicalMemory,TotalVisibleMemorySize,FreeVirtualMemory; Get-Process java | ft Id,CPU,WorkingSet64,PagedMemorySize64")
    look("windows-sockets", f"{SYS}/netstat.exe", "-ano", "-p", "TCP")
    java = look("jvms", f"{DESK}/jdk/bin/jps.exe", "-v")
    for n, d in mine(name):
        for x in java.splitlines():
            if f"-Dosrstest.marker=osrs-test-run{n}" in x.split():
                pid, main = x.split()[:2]
                look(f"{n}-{main}-stacks", f"{DESK}/jdk/bin/jhsdb.exe", "jstack", "--locks", "--pid", pid)   # a debugger's read: RuneLite's JVM refuses jstack's own, and a frozen one answers none. It loses its session by it
        for f in "launch.log", "home/.runelite/logs/client.log":
            if os.path.exists(f"{d}/{f}"):
                shutil.copyfile(f"{d}/{f}", f"{top}/{n}-{os.path.basename(f)}")
    look("processes", "ps", "-eo", "pid,ppid,etimes,stat,wchan:30,args")
    look("kernel", "journalctl", "-k", "--since", "-5min", "--no-pager")
    return top


def end(n: str) -> None:
    for pid in marked(n):
        windows(f"{SYS}/taskkill.exe", "/F", "/T", "/PID", pid, ok=lambda rc: True)


def remove(n: str, d: str) -> None:
    """Its JVMs stopped, then its directory, the owner file last so a killed stop runs again."""
    while True:
        end(n)
        for e in os.scandir(d):
            if e.name != "owner":
                shutil.rmtree(e.path, ignore_errors=True) if e.is_dir() else subprocess.run(["rm", "-f", e.path], capture_output=True)
        if not marked(n) and os.listdir(d) == ["owner"]:
            break
        time.sleep(1)   # a file a JVM still holds: it is stopping
    shutil.rmtree(d)   # mine() no longer lists it


def recordings(name: str) -> set:
    """RSProx's recording of each login of that server's desktops, from the moment the login begins: it is <name>.bin.part alone until its first
    write, some minutes in or at the logout, and <name>.bin from then on."""
    return {b.removesuffix(".part") for _, d in mine(name) for x in ("bin", "bin.part") for b in glob.glob(f"{d}/home/.rsprox/binary/*/*.{x}")}


def written(b: str) -> int:
    """When RSProx last wrote that recording, 0 before its first write."""
    try:
        return os.stat(b).st_mtime_ns
    except FileNotFoundError:
        return 0


def decoded(d: str, bins: list) -> tuple:
    """({recording: its text}, {recording: why there is none}) of those recordings of the desktop in d: one JVM decodes them all, by the RSProx they
    came through. One that ends it is refused, and those after it go to another; a JVM that never began, or was killed (both exit 1), is the host's."""
    texts, bad = {}, {}
    while bins:
        with open(f"{d}/decode", "w") as f:
            f.writelines(os.path.relpath(b, f"{d}/home/.rsprox/binary") + "\n" for b in bins)
        said = windows(f"{DESK}/jdk/bin/java.exe", f"-Duser.home={win(d)}\\home", "-cp", compiled()[0], "Transcriber", win(f"{d}/decode"), ok=lambda rc: rc != 1)
        last = " ".join(said.split())[-300:]
        got = {int(i): (how, why) for i, how, why in re.findall(r"(?m)^recording (\d+) (at|decoded|refused) ?(.*)$", said)}
        if not got:
            raise Failed(f"the recordings of {d} are not decoded: {last or 'java.exe ended without a word'}")
        for i, (how, why) in got.items():
            if how == "decoded":
                with open(bins[i].removesuffix(".bin") + ".txt", errors="replace") as f:
                    texts[bins[i]] = f.read()
            else:
                bad[bins[i]] = f"RSProx does not decode {os.path.basename(bins[i])}: {why or 'java.exe ended: ' + last}"
        bins = bins[max(got) + 1:]
    return texts, bad


def transcripts(name: str, *ports, only=None) -> tuple:
    """What RSProx recorded of each desktop of that server, as ({recording: its text}, {recording: why there is none}): those that run, named by their
    ports, are logged out, which writes the rest of their recordings, and each is decoded, or those in `only` alone. A login in neither is of
    a desktop `again` ended before anything was played on it."""
    texts, bad = {}, {}
    for port in ports:
        n = str(desktop_login.split(port)[0] - 7779)
        parts = glob.glob(f"{DESK}/run/{n}/home/.rsprox/binary/*/*.bin.part")
        was = {p: written(p.removesuffix(".part")) for p in parts}
        desktop_login.act(port, "logout")
        # the login screen comes before the write; a recording that was closed earlier is not written again, and loses its .part within a minute
        while any(os.path.exists(p) and written(p.removesuffix(".part")) == at for p, at in was.items()):
            if not marked(n):
                raise Failed(f"desktop {n} ended before RSProx wrote its recording")
            time.sleep(1)
        bad |= {b: f"RSProx never wrote {os.path.basename(b)}" for b in (p.removesuffix(".part") for p in was) if not written(b) and (only is None or b in only)}
    for _, d in mine(name):
        for known, more in zip((texts, bad), decoded(d, [b for b in sorted(glob.glob(f"{d}/home/.rsprox/binary/*/*.bin")) if only is None or b in only])):
            known |= more
    return texts, bad


def stop(name: str, who: str = "") -> int:
    gone = mine(name, who)
    for n, d in gone:
        remove(n, d)
    return len(gone)


def main(a: list) -> int:
    who = script = ""
    if a[:1] == ["start"] and a[-2:-1] == ["for"]:
        a, script = a[:-2], a[-1]
        since = store.pid_start(int(script)) if script.isdecimal() else 0
        if not since:
            print(f"no process {script} runs: for takes the pid of the process the desktop goes with")
            return 2
        script = f"{int(script)} {since}"
    if a[-2:-1] == ["as"]:
        a, who = a[:-2], a[-1]
    try:
        if a[:1] in (["start"], ["again"], ["stop"]) and len(a) > 1:
            room.hold(server.container(a[1]))   # no sweep looks at its desktops meanwhile
        if a[:1] == ["start"] and (len(a) == 2 or a[2:] == ["admin"]):
            port, account = start(a[1], len(a) == 3, who, script)
            print(f"LOGGED_IN {a[1]}: devtools port {port} account {account}")
        elif a[:1] == ["again"] and (len(a) == 3 or a[3:] == ["admin"]):
            port, account = again(a[1], a[2], len(a) == 4)
            print(f"LOGGED_IN {a[1]}: devtools port {port} account {account}")
        elif a[:1] == ["stop"] and len(a) == 2:
            print(f"stopped {stop(a[1], who)} of {a[1]}")
        else:
            print(__doc__)
            return 2
    except Failed as e:
        print(e)
        return 75
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
