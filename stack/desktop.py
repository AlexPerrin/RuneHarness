#!/usr/bin/env python3
"""The desktops of a test server (docs/ARCHITECTURE.md "Stack"): RuneLite through RSProx, each in a container with a virtual screen.

  stack/desktop.py start <name> [admin]   one more desktop on server-of-<name>, signed in and logged in; prints its devtools port
  stack/desktop.py stop <name>            every desktop of that server, gone
A desktop is one directory, DESKTOP_DIR/run/<N>, claimed by its mkdir and holding all that is known of it: owner, guard (the token
its devtools endpoint requires), launch.log, its own home. Its JVMs run in the container hd-desktop-<N>; nothing outside that
container is ever stopped.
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
import server  # noqa: E402
from server import Failed, sh  # noqa: E402

DESK = os.environ.get("DESKTOP_DIR") or os.path.expanduser("~/osrs-test")   # the launcher refuses a home outside an osrs-test directory
RSPROX = "95bc1dd55ec2b14d59bc913b72c7b5e1edd03fe2"   # blurite/rsprox: it has an osrs-<rev> module for every revision below
RUNELITE = {   # client revision -> static.runelite.net commit (archive.rsprox.net/runelite/index.json): RSProx maps none for ours
    "241": "e617bef1a7f5c39fbe8768994d27d638941efd5d", "242": "b4dab8e7cfdef726c45d2772d60d8a633d397361", "243": "3607010f98483ce274c7314324b2243233726bf2"}

JAGEX = ("oldschool.runescape.com", "oldschool.config.runescape.com", "secure.runescape.com", "auth.runescape.com", "services.runescape.com",
         "www.runescape.com", "www.jagex.com", "auth.jagex.com", "account.jagex.com")


def listening() -> set:
    rows = [x.split() for f in ("/proc/net/tcp", "/proc/net/tcp6") for x in open(f).read().splitlines()[1:]]
    return {int(r[1].rsplit(":", 1)[1], 16) for r in rows if r[3] == "0A"}


def container(n: str) -> str:
    return f"hd-desktop-{n}"


def image() -> str:
    """The desktops' runtime, built once per source."""
    with open(f"{HERE}/Dockerfile.desktop", "rb") as f:
        tag = f"hd-desktop:{hashlib.sha1(f.read()).hexdigest()[:12]}"
    if not sh("docker", "images", "-q", tag):
        sh("docker", "build", "-q", "-t", tag, "-f", f"{HERE}/Dockerfile.desktop", HERE)
    return tag


def user() -> str:
    return f"{os.getuid()}:{os.getgid()}"


def java(*a, check=True) -> str:
    """A JDK tool on files of DESK, in a container with no network."""
    return sh("docker", "run", "--rm", "--network", "none", "-u", user(), "-v", f"{DESK}:{DESK}", "-v", f"{HERE}:{HERE}:ro", image(), *a, check=check)


def pids(n: str) -> list:
    """The processes of desktop n, none when its container is not running."""
    return sh("docker", "top", container(n), "-eo", "pid", check=False).split()[1:]


def sockets(pid: str) -> set:
    """The socket inodes a process holds. One that ended holds none; one that may not be read raises, so foreign() never passes unread."""
    out = set()
    try:
        for fd in os.listdir(f"/proc/{pid}/fd"):
            try:
                if m := re.match(r"socket:\[(\d+)\]", os.readlink(f"/proc/{pid}/fd/{fd}")):
                    out.add(m[1])
            except FileNotFoundError:
                pass
    except FileNotFoundError:
        pass
    return out


def address(x: str) -> tuple:
    """(IPv4 address, port) of a /proc/net/tcp field; an IPv6 one that maps no IPv4 gives its hex."""
    host, port = x.split(":")
    if len(host) == 32 and host[:24] != "0000000000000000FFFF0000":
        return host, int(port, 16)
    return socket.inet_ntoa(bytes.fromhex(host[-8:])[::-1]), int(port, 16)


def connections() -> list:
    """(remote address, port, inode) of every TCP socket of this host's network."""
    out = []
    for f in "/proc/net/tcp", "/proc/net/tcp6":
        for r in (x.split() for x in open(f).read().splitlines()[1:]):
            out.append((*address(r[2]), r[9]))
    return out


def foreign(n: str) -> list:
    """The connections of desktop n's processes to an address a Jagex host has."""
    theirs = set()
    for host in JAGEX:
        try:
            theirs |= {x[4][0] for x in socket.getaddrinfo(host, 443, socket.AF_INET)}
        except socket.gaierror:
            pass   # a name with no address has nothing to connect to
    held = set().union(*(sockets(p) for p in pids(n)))
    return sorted({f"{a}:{p}" for a, p, inode in connections() if inode in held and a in theirs})


def proxy_base() -> int:
    """The least RSProx port skip whose 51 desktops' ports (43600 and 43701 up) avoid the ephemeral range."""
    lo, hi = map(int, open("/proc/sys/net/ipv4/ip_local_port_range").read().split())
    for skip in range(65535 - 43751):
        if not (lo <= 43751 + skip and hi >= 43600 + skip):
            return skip
    raise Failed("no RSProx ports outside the ephemeral range")


def compiled() -> tuple:
    """The launcher's class directory and the endpoint's owner check, each built once per source into the template."""
    if not os.path.isdir(f"{DESK}/rsprox/lib-{RSPROX[:12]}"):
        sh("bash", f"{HERE}/desktop_template.sh", DESK, RSPROX)
    lib = f"{DESK}/rsprox/lib-{RSPROX[:12]}"
    made = []
    for source, kind in ("OsrsTestLauncher.java", "launcher"), ("DevtoolsOwner.java", "owner"):
        text = open(f"{HERE}/{source}").read()
        out = f"{DESK}/rsprox/{kind}-{hashlib.sha1((text + RSPROX).encode()).hexdigest()[:12]}"
        if not os.path.isdir(out):
            tmp = f"{out}.{os.getpid()}"
            os.makedirs(f"{tmp}/c")
            if kind == "launcher":
                java("javac", "-nowarn", "-cp", f"{lib}/*", "-d", f"{tmp}/c", f"{HERE}/{source}")
            else:
                java("javac", "-nowarn", "--add-exports", "jdk.httpserver/sun.net.httpserver=ALL-UNNAMED", "--add-exports",
                     "java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED", "-d", f"{tmp}/c", f"{HERE}/{source}")
                open(f"{tmp}/m", "w").write("Premain-Class: DevtoolsOwner\nCan-Retransform-Classes: true\n")
                java("jar", "cfm", f"{tmp}/owner.jar", f"{tmp}/m", "-C", f"{tmp}/c", ".")
            try:
                os.rename(tmp, out)
            except OSError:   # another start placed it first
                shutil.rmtree(tmp)
        made.append(out)
    return f"{made[0]}/c:{lib}/*", f"{made[1]}/owner.jar"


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


def mine(name: str) -> list:
    """(N, directory) of each desktop of that server."""
    out = []
    for n in sorted(os.listdir(f"{DESK}/run") if os.path.isdir(f"{DESK}/run") else [], key=int):
        try:
            if open(f"{DESK}/run/{n}/owner").read().split(" ")[0] == f"v10:{name}":
                out.append((n, f"{DESK}/run/{n}"))
        except OSError:
            pass
    return out


def claim(name: str) -> tuple:
    os.makedirs(f"{DESK}/run", exist_ok=True)
    busy = listening()
    for n in range(1, 52):
        if 7779 + n not in busy:
            try:
                os.mkdir(f"{DESK}/run/{n}")
            except FileExistsError:
                continue
            open(f"{DESK}/run/{n}/owner", "w").write(f"v10:{name} {os.getpid()}-{time.time_ns()}")
            return str(n), f"{DESK}/run/{n}"
    raise Failed("no free desktop instance")


def start(name: str, admin: bool = False) -> tuple:
    on, state = server.labels(name), os.path.join(server.STATE, name)
    if not on:
        raise Failed(f"no server of {name}: stack/server.py up")
    rev = on["hd.revision"]
    if rev not in RUNELITE:
        raise Failed(f"no RuneLite for client revision {rev}: add its commit to RUNELITE in stack/desktop.py")
    classpath, agent = compiled()
    n, d = claim(name)
    try:
        account = f"h{int(hashlib.sha1(name.encode()).hexdigest(), 16) % 10**9:09d}{n}"   # a login name takes 12; digits only: letters of a hash can spell a word Central's list refuses (a55)
        session, character = sign_in(state, on["hd.https"], account)
        if admin:   # read at the login
            server.sql(name, f"update accounts set rights = 'ADMINISTRATOR' where lower(account_name) = '{account}'")
        launch(name, n, d, state, on, classpath, agent, account, session, character)
        port = 7779 + int(n)
        got = desktop_login.act(port, "login")
        if got != "LOGGED_IN":
            raise Failed(f"desktop {n}: {got}")
        if bad := foreign(n):
            raise Failed(f"desktop {n} is connected to Jagex ({', '.join(bad)}): stopped")
    except BaseException:
        shutil.copy(f"{d}/launch.log", f"{state}/failed-desktop.log") if os.path.exists(f"{d}/launch.log") else None
        remove(n, d)
        raise
    return port, account


def launch(name, n, d, state, on, classpath, agent, account, session, character) -> None:
    """The desktop's container, until its devtools endpoint listens."""
    home, port = f"{d}/home", 7779 + int(n)
    shutil.copytree(f"{DESK}/home", home, dirs_exist_ok=True, ignore=shutil.ignore_patterns("screenshots", "logs", "main_file_cache.*"))
    cache = f"{home}/.rlcustom/jagexcache/oldschool/LIVE"   # the disk cache is the server's own: a login fetches no group over JS5
    os.makedirs(cache, exist_ok=True)
    sh("docker", "cp", f"{server.container(name)}:/app/.data/cache/LIVE/.", cache)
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
    open(f"{d}/guard", "w").write(secrets.token_hex(16))
    shutil.copyfile(f"{state}/token/tls.pem", f"{home}/tls.pem")   # beside the JDK's CAs, this server's certificate
    java("sh", "-c", 'cp "$JAVA_HOME/lib/security/cacerts" "$1/trust.p12" && chmod u+w "$1/trust.p12" && keytool -importcert -noprompt -alias harness -storepass changeit -keystore "$1/trust.p12" -file "$1/tls.pem"', "sh", home)
    env = {**os.environ, "JX_SESSION_ID": session, "JX_CHARACTER_ID": character, "JX_DISPLAY_NAME": account,
           "JAVA_TOOL_OPTIONS": " ".join([
               f"-Duser.home={home}", f"-javaagent:{agent}", "-Dcom.sun.net.httpserver.HttpServerProvider=DevtoolsOwner",
               "--add-exports=jdk.httpserver/sun.net.httpserver=ALL-UNNAMED", f"-Dosrstest.devtools={port}:{d}/guard",
               f"-Dosrstest.refusals={d}/refused-urls.log", f"-Djavax.net.ssl.trustStore={home}/trust.p12", "-Djavax.net.ssl.trustStorePassword=changeit"])}
    log = f"{d}/launch.log"
    passed = [x for v in ("JAVA_TOOL_OPTIONS", "JX_SESSION_ID", "JX_CHARACTER_ID", "JX_DISPLAY_NAME") for x in ("-e", v)]   # by name: no value on a command line
    sh("docker", "run", "-d", "--init", "--name", container(n), "--label", f"hd.desktop=v10:{name}", "--network", "host", "--memory=3g", "-u", user(),
       "-v", f"{DESK}:{DESK}", "-w", d, "-e", f"HOME={home}", *passed, image(), "sh", "-c", 'exec "$@" > launch.log 2>&1', "sh",
       "xvfb-run", "-a", "java", f"-Dosrstest.portskip={proxy_base() + int(n) - 1}", f"-Dosrstest.target={target}", "-Dosrstest.token=true",
       f"-Dosrstest.revision={on['hd.revision']}", "-cp", classpath, "OsrsTestLauncher", env=env)
    while port not in listening():
        text = open(log, errors="replace").read() if os.path.exists(log) else ""
        if sh("docker", "inspect", "-f", "{{.State.Running}}", container(n), check=False) != "true":
            raise Failed(f"desktop {n} exited: {next((x for x in text.splitlines() if 'REFUSING' in x or 'Exception' in x), text[-300:])}")
        if "ERROR" in text and (m := re.search(r"ERROR.*Launcher\.main:.*\n?.*", text)):   # its error dialog keeps the JVM alive
            raise Failed(f"desktop {n}: the RuneLite launcher failed: {m[0][:300]}")
        client = f"{home}/.runelite/logs/client.log"
        if os.path.exists(client) and (m := re.search(rf"Failed to start MCP server on port {port}.*\n?.*", open(client, errors="replace").read())):
            raise Failed(f"desktop {n}: {m[0][:300]}")
        time.sleep(2)
    # what this start downloaded and verified, kept in the template: the next one downloads nothing
    for x, mirror in (".rsprox/runelite-launcher", True), (".runelite/repository2", False):
        if os.path.isdir(f"{home}/{x}"):
            if mirror:
                shutil.rmtree(f"{DESK}/home/{x}", ignore_errors=True)
            shutil.copytree(f"{home}/{x}", f"{DESK}/home/{x}", dirs_exist_ok=True)


def remove(n: str, d: str) -> None:
    """Its container removed, then its directory, the owner file last so a killed stop runs again."""
    sh("docker", "rm", "-f", container(n), check=False)
    if pids(n):
        raise Failed(f"desktop {n}: its container did not stop")
    for e in os.scandir(d):
        if e.name != "owner":
            shutil.rmtree(e.path) if e.is_dir(follow_symlinks=False) else os.remove(e.path)
    shutil.rmtree(d)   # mine() no longer lists it


def transcripts(name: str) -> list:
    """What RSProx recorded of each desktop of that server, as text: each is logged out, which ends its recording, and the
    recording decoded by the RSProx it ran through."""
    out = []
    for n, d in mine(name):
        desktop_login.act(7779 + int(n), "logout")
        folder = f"{d}/home/.rsprox/binary"
        for i, b in enumerate(sorted(glob.glob(f"{folder}/*/*.bin"))):
            shutil.copy(b, f"{folder}/ours{i}.bin")
            java("java", f"-Duser.home={d}/home", "-cp", f"{DESK}/rsprox/lib-{RSPROX[:12]}/*", "net.rsprox.proxy.cli.TranscribeCommandKt", "-name", f"ours{i}", check=False)
            if os.path.exists(f"{folder}/ours{i}.txt"):
                out.append(open(f"{folder}/ours{i}.txt", errors="replace").read())
    return out


def stop(name: str) -> int:
    gone = mine(name)
    for n, d in gone:
        remove(n, d)
    return len(gone)


def main(a: list) -> int:
    try:
        if a[:1] == ["start"] and (len(a) == 2 or a[2:] == ["admin"]):
            port, account = start(a[1], len(a) == 3)
            print(f"LOGGED_IN {a[1]}: devtools port {port} account {account}")
        elif a[:1] == ["stop"] and len(a) == 2:
            print(f"stopped {stop(a[1])} of {a[1]}")
        else:
            print(__doc__)
            return 2
    except Failed as e:
        print(e)
        return 75
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
