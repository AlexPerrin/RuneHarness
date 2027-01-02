#!/usr/bin/env python3
"""A test server of one checked tree (docs/ARCHITECTURE.md "Stack").

  stack/server.py image <checkout>            server:<tree> from what ./check built there, as upstream's release bundle, and
                                              osrs-mcp:<tree>, that tree's lookups on the same data (mcp/osrs-mcp.sh);
                                              its clientscripts, decompiled, in state/clientscripts/<tree>/
  stack/server.py up <name> <tree> [quests]   server-of-<name> on free ports; quests: respect-progress (default) or assume-completed
  stack/server.py resume <name>               the same again on its database
  stack/server.py down <name>                 gone, its database too
  stack/server.py log <name> [regex]
  stack/server.py deploy <name> <repo> <commit> <game> <https> <http>   that commit's server on those ports, on <name>'s database
                                              as it is, once no client replay plays on it; what ran before is put back when it does not get ready;
                                              state/clientscripts/<name> is then its tree's
  stack/server.py running <name>              the commit a deploy left running, and what else a deploy would change
The container's labels are the only record of what runs. exit 0 done · 75 the host's fault or the server's: the last line says
"""
import contextlib
import fcntl
import glob
import hashlib
import hmac
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import tomllib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "harness")]
import facts  # noqa: E402
import hook  # noqa: E402
import issuer  # noqa: E402
import javcheck  # noqa: E402
import room  # noqa: E402
import store  # noqa: E402
from room import CouldNotRun as Failed  # noqa: E402

STATE = hook.STACKS

# Central seeds a dev realm (every login an administrator, xp at 150x): the realm as live, and world 256 beside 255 to switch to.
REALM = "update realms set dev_mode = 0, player_xp_rate_in_hundreds = 100, global_xp_rate_in_hundreds = 100"
WORLD = """insert into worlds (world_id, sort_order, population, {c}) select 256, 1, 0, {c} from worlds
 where world_id = 255 and not exists (select 1 from worlds where world_id = 256)"""
# What each deploy does to the accounts it keeps: those the harness made, known by their names' form (`account`, and the letters it had once), are
# administrators until then at most. Their start makes them so, and the names and passwords of older ones are told by this repo.
ORDINARY = """update accounts set rights = default where rights = 'ADMINISTRATOR' and lower(account_name) ~ '^h[0-9a-f]{9}([0-9]{1,2}|m)$' returning id"""


def sh(*a, check=True, **k) -> str:
    r = subprocess.run(a, capture_output=True, text=True, **k)
    if check and r.returncode:
        raise Failed(f"{' '.join(a[:3])}: {(r.stderr.strip() or r.stdout.strip())[-400:]}")
    return r.stdout.strip()


def imaged(tree: str) -> bool:
    """All made of it is there, and stays while this process lives."""
    room.hold(tree)
    return os.path.isdir(scripts(tree)) and all(sh("docker", "images", "-q", f"{name}:{tree}") for name in ("server", "osrs-mcp"))


def scripts(of: str) -> str:
    """A tree's clientscripts, decompiled; of a deployed server's name, a link to its tree's."""
    return os.path.join(store.STATE, "clientscripts", of)


def keep_scripts(checkout: str, tree: str) -> None:
    """All the packer compiled, in one folder: the stock scripts it unpacked less those our packs replace, and the packs' own,
    which it reads where they are."""
    if os.path.isdir(scripts(tree)):
        return
    packer, new = os.path.join(checkout, "build/check/data/OpenRune/cs2"), os.path.join(checkout, "build", "clientscripts")
    try:
        with open(os.path.join(packer, "neptune.toml"), "rb") as f:
            sources = tomllib.load(f)["sources"]
    except FileNotFoundError:
        raise Failed(f"no clientscripts in {packer}: ./check packs them")
    shutil.rmtree(new, ignore_errors=True)
    os.makedirs(new)
    for at in (os.path.join(packer, x) for x in sources if x != ".prelude/"):   # the prelude declares the commands: no script
        shutil.copytree(at, new, dirs_exist_ok=True) if os.path.isdir(at) else shutil.copy2(at, new)
    os.makedirs(os.path.dirname(scripts(tree)), exist_ok=True)
    try:
        os.rename(new, scripts(tree))
    except OSError:   # another checkout of the same tree kept its own meanwhile
        if not os.path.isdir(scripts(tree)):
            raise
        shutil.rmtree(new)


def linked(name: str, tree: str) -> bool:
    return os.path.isdir(scripts(tree)) and os.path.realpath(scripts(name)) == os.path.realpath(scripts(tree))


def link(name: str, tree: str) -> None:
    """In one step: a reader finds the scripts of the tree before or of this one."""
    new = scripts(f"{name}.new")
    if os.path.lexists(new):
        os.remove(new)
    os.symlink(tree, new)
    os.replace(new, scripts(name))


def image(checkout: str) -> str:
    """server.jar, game.yml and .data without raw-cache (release-server.yml), and no key or database; on it, osrs-mcp's image."""
    if sh("git", "-C", checkout, "status", "--porcelain", "--untracked-files=no", "--", ".", ":!.data"):
        raise Failed(f"{checkout} has changes no tree holds")
    tree = sh("git", "-C", checkout, "rev-parse", "HEAD^{tree}")
    room.hold(tree)   # before anything of it is there for a sweep to take
    keep_scripts(checkout, tree)
    if imaged(tree):
        return tree
    jar = os.path.join(checkout, "server/app/build/libs/server.jar")
    if not os.path.exists(jar):
        raise Failed(f"no {jar}: ./check builds it")
    mcp = sorted(glob.glob(os.path.join(checkout, "tools/osrs-mcp/build/distributions/osrs-mcp-*.tar")), key=os.path.getmtime)
    if not mcp:
        raise Failed(f"no osrs-mcp in {checkout}/tools/osrs-mcp/build/distributions: ./check builds it")
    with_ = os.path.join(checkout, "build", "image")
    shutil.rmtree(with_, ignore_errors=True)
    os.makedirs(with_)
    try:
        shutil.copy(jar, with_)
        shutil.copy(os.path.join(checkout, "game.example.yml"), os.path.join(with_, "game.yml"))
        no = {"raw-cache", "postgres", "client.key", "game.key"}
        data = os.path.join(checkout, ".data")
        shutil.copytree(data, os.path.join(with_, ".data"), ignore=lambda d, names: no & set(names) if d == data else ())
        if not sh("docker", "images", "-q", f"server:{tree}"):
            sh("docker", "build", "-q", "--label", f"hd.tree={tree}", "-f", os.path.join(HERE, "Dockerfile"), "-t", f"server:{tree}", with_)
        shutil.copy(mcp[-1], os.path.join(with_, "osrs-mcp.tar"))
        sh("docker", "build", "-q", "--build-arg", f"TREE={tree}", "-f", os.path.join(HERE, "Dockerfile.osrs-mcp"), "-t", f"osrs-mcp:{tree}", with_)
    finally:
        shutil.rmtree(with_, ignore_errors=True)
    return tree


def built(checkout: str, base: str) -> str:
    """The tree's images and clientscripts, its server built here when no check of this checkout has."""
    tree = sh("git", "-C", checkout, "rev-parse", "HEAD^{tree}")
    if not imaged(tree) and not os.path.exists(os.path.join(checkout, "server/app/build/libs/server.jar")):
        with room.build(facts.config()) as scope:
            r = subprocess.run([*scope, "./check", "--base", base, "cache", "build"], cwd=checkout, capture_output=True, text=True)
        if r.returncode:
            raise Failed(f"{checkout} does not build: {r.stdout.strip()[-300:]}")
    return image(checkout)


def container(name: str) -> str:
    return f"server-of-{name}"


def labels(name: str) -> dict:
    out = sh("docker", "inspect", "-f", "{{json .Config.Labels}}", container(name), check=False)
    return json.loads(out) if out else {}


def logs(name: str) -> str:
    return subprocess.run(["docker", "logs", container(name)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace").stdout


@contextlib.contextmanager
def used(name: str, alone: bool = False):
    """Held by what plays on a server it did not start, and alone by what replaces that server: each waits for the other to end.
    Both take their turn first, so replays that keep coming do not hold a deploy off for good. Freed when the process dies."""
    os.makedirs(STATE, exist_ok=True)
    with open(os.path.join(STATE, f"{name}.lock"), "a") as f:
        with open(os.path.join(STATE, f"{name}.turn"), "a") as turn:
            fcntl.flock(turn, fcntl.LOCK_EX)
            fcntl.flock(f, fcntl.LOCK_EX if alone else fcntl.LOCK_SH)
        yield


def tail(c: str, lines: str) -> str:
    """The last lines of a container's log, its starts' all, each after docker's stamp of it."""
    r = subprocess.run(["docker", "logs", "-t", "--tail", lines, c], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    if r.returncode:
        raise Failed(f"{c} does not run: {r.stdout.strip()[-300:]}")
    return r.stdout


def place(c: str) -> str:
    """Where a container's log ends now: its last line's stamp, a name of that line to the nanosecond and never a time to compare, since the
    machine's clock is set back at any moment. '' of an empty log."""
    return tail(c, "1").split(" ", 1)[0]


def after(c: str, at: str) -> str:
    """What a container logged after that place, read from the log's end. A log without that line is another container's, or dropped it: all of it is after."""
    for lines in ("256", "4096", "65536", "all") if at else ():
        _, found, log = ("\n" + tail(c, lines)).rpartition(f"\n{at} ")
        if found:
            return log.partition("\n")[2]
    return log if at else tail(c, "all")


def ready(name: str, at: str = "") -> None:
    """Until "Server ready in" after that place, taken before the container was started again, or it has died: a dead main thread can leave the process alive."""
    c = container(name)
    while True:
        up = sh("docker", "inspect", "-f", "{{.State.Running}}", c) == "true"   # before the log: one that stopped has logged its last
        if "Server ready in" in (log := after(c, at)):
            return
        died = re.findall('.*Exception in thread "main".*', log)
        if died or not up:
            raise Failed(f"{c} did not get ready: {(died or log.strip().splitlines()[-1:] or [''])[0][:300]}")
        time.sleep(1)


def sql(name: str, statement: str) -> str:
    log = logs(name)
    port = re.findall(r"jdbc:postgresql://localhost:(\d+)", log)[-1]
    return sh("docker", "run", "--rm", "--network", f"container:{container(name)}", "postgres:16-alpine", "psql", "-h", "127.0.0.1", "-p", port,
              "-U", "postgres", "-d", "postgres", "-v", "ON_ERROR_STOP=1", "-tAqc", statement)


def derived(what: str) -> str:
    """Of state/accounts.secret, made once, which no log, command line or environment holds."""
    at = os.path.join(store.STATE, "accounts.secret")
    if not os.path.exists(at):
        os.makedirs(store.STATE, exist_ok=True)
        fd, new = tempfile.mkstemp(dir=store.STATE, prefix="accounts.")   # its owner's alone to read
        with os.fdopen(fd, "wb") as f:
            f.write(secrets.token_bytes(32))
        with contextlib.suppress(FileExistsError):   # another start's, made meanwhile: whole, as this one is when it is there
            os.link(new, at)
        os.remove(new)
    with open(at, "rb") as f:
        return hmac.new(f.read(), what.encode(), "sha256").hexdigest()


def account(of: str, tail: str) -> str:
    """The name of a client's account. A login name takes 12; digits only: letters of a hash can spell a word Central's list refuses (a55).
    It is of the secret too: another secret's password never meets an account that has one."""
    return f"h{int(derived('name ' + of), 16) % 10**9:09d}{tail}"


def password(account: str) -> str:
    """What a client signs in to its account with, and registers it with at the first sign-in."""
    return derived("password " + account)[:32]


def administrator(name: str, account: str) -> None:
    """The account, which a sign-in at Central has registered: the login that follows reads its rights."""
    if not sql(name, f"update accounts set rights = 'ADMINISTRATOR' where lower(account_name) = '{account}' returning id"):
        raise Failed(f"Central holds no account {account} to make an administrator")


def free_ports(n: int) -> list:
    held = [socket.socket() for _ in range(n)]
    try:
        for s in held:
            s.bind(("127.0.0.1", 0))
        return [s.getsockname()[1] for s in held]
    finally:
        for s in held:
            s.close()


def game_yml(y: str, quests: str, token: str) -> str:
    """The image's (y) with the sign-in's secret; a test's (quests) also with that quest mode and no idle logout: a run's client
    idles while its agent reads."""
    if quests:
        y, n = re.subn(r'(?ms)^(  quest-requirements:.*?^    mode: *)"[^"]*"', rf'\1"{quests}"', y, count=1)
        if n != 1:
            raise Failed("game.yml has no quest-requirements mode")
        y = re.sub(r"(?m)^( *idle-logout: *)\S+", r"\1false", y)
    y, n = re.subn(r"(?m)^central:$", "central:\n  http-port: 9090", y, count=1)   # the port upstream's test server serves
    if n != 1:
        raise Failed("game.yml has no central block")
    return y + "\n" + token + "\n"


def jav_config(rev: str, https: int, http: int) -> str:
    """Every client's, served by the game's own Central. A desktop takes params 11 and 22 to https, the APK as written; the world
    list (17) every client takes as written, and a mobile reaches no TLS: it is on the plain port, the same on every client."""
    base, plain = f"https://127.0.0.1:{https}", f"http://127.0.0.1:{https}/"
    text = open(os.path.join(HERE, "jav_config.ws.template")).read()
    for k, v in {"HTTP_BASE": base, "REVISION": rev, "WORLD_HOST": "127.0.0.1", "WORLD_ID": "255", "WORLD_FLAGS": "1", "MEMBERS_WORLD": "true"}.items():
        text = text.replace("{{%s}}" % k, v)
    text = re.sub(r"(?m)^param=(11|20|22|28)=.*$", rf"param=\1={plain}", text)
    return re.sub(r"(?m)^param=17=.*$", f"param=17=http://127.0.0.1:{http}/worldslist.ws", text)


def keys(d: str) -> None:
    """The pair of state/key, which our APK carries; a new one where there is none, for desktops alone."""
    shared = os.path.join(os.path.dirname(STATE), "key")
    if os.path.exists(f"{shared}/client.key") and not os.path.exists(f"{d}/client.key"):
        for f in ("game.key", "client.key"):
            shutil.copy2(f"{shared}/{f}", d)
    if not os.path.exists(f"{d}/client.key"):
        sh("openssl", "genpkey", "-algorithm", "RSA", "-pkeyopt", "rsa_keygen_bits:1024", "-out", f"{d}/game.key")
        n = sh("openssl", "rsa", "-noout", "-modulus", "-in", f"{d}/game.key").split("=")[1].lower()
        open(f"{d}/client.key", "w").write(f"Exponent: 10001\nModulus: {n}")


def given(name: str, y: str, quests: str, commit: str, game, https, http) -> tuple:
    """All a server is given besides its image, whose game.yml is y: the files written for it, where each of its files goes, its
    container's options; and the digest of them all and of what a deploy does to its accounts, by which a deployed one is known to be given what it would be now."""
    d, at = os.path.join(STATE, name), "" if commit else "127.0.0.1:"
    files = {"game.yml": game_yml(y, quests, issuer.key(f"{d}/token")), "jav_config.ws": jav_config(revision(y), https, http)}
    to = {"game.key": ".data/game.key", "client.key": ".data/client.key", "game.yml": "game.yml", "jav_config.ws": "jav_config.ws",
          "token/tls.p12": ".data/central-tls.p12"}
    options = [*(["--restart", "unless-stopped"] if commit else ["--cpus=4"]),
               "-p", f"{at}{game}:43594", "-p", f"{at}{https}:8443", "-p", f"{at}{http}:9090", "-v", f"{container(name)}:/app/.data/postgres",
               "-e", f"OPENRUNE_SIGN_IN_TOKEN_SECRET={open(f'{d}/token/secret').read()}", "-e", "OPENRUNE_HTTP_TLS_PORT=8443",
               "-e", "OPENRUNE_HTTP_TLS_KEYSTORE=/app/.data/central-tls.p12", "-e", "OPENRUNE_HTTP_TLS_KEYSTORE_PASSWORD=changeit",
               "-e", "OPENRUNE_JAV_CONFIG_URL_TEMPLATE=file:///app/jav_config.ws"]
    return files, to, options, hashlib.sha256(json.dumps([files, to, options, ORDINARY]).encode()).hexdigest()


def revision(y: str) -> str:
    return re.search(r"(?m)^revision: *(\d+)", y)[1]


def cleared(d: str) -> None:
    """What the server before it left, but not the record of a mobile that may still be up: only what reads it can stop that one."""
    for f in glob.glob(f"{d}/*"):
        if not os.path.basename(f).startswith("mobile"):
            shutil.rmtree(f) if os.path.isdir(f) else os.remove(f)


def up(name: str, tree: str, quests: str = "respect-progress", keep: bool = False, commit: str = "", ports: list = (), owner: int = 0) -> dict:
    """owner: the process it is for, gone with it (stack/sweep.py); 0: a person's. ports: a deploy's, open to the network as the phone needs; a test's are free ones of this host alone."""
    if quests not in ("respect-progress", "assume-completed") and not commit:
        raise Failed(f'quests "{quests}": respect-progress or assume-completed')
    room.hold(tree)
    room.hold(container(name))
    if owner:
        store.sweep(owner)
    if not sh("docker", "images", "-q", f"server:{tree}"):
        raise Failed(f"no image server:{tree}: stack/server.py image <checkout>")
    d, volume = os.path.join(STATE, name), container(name)
    if keep:
        gone(name)
    else:
        down(name)
        cleared(d) if not commit else None   # a deploy's keys are every client's
        sh("docker", "run", "--rm", "-u", "0", "-v", f"{volume}:/v", "--entrypoint", "chown", f"server:{tree}", "1000:1000", "/v")
    os.makedirs(d, exist_ok=True)
    keys(d)
    y = sh("docker", "run", "--rm", "--entrypoint", "cat", f"server:{tree}", "/app/game.yml")
    game, https, http = ports or free_ports(3)
    files, to, options, digest = given(name, y, quests, commit, game, https, http)
    foreign = javcheck.foreign(files["jav_config.ws"])
    if foreign:
        raise Failed(f"jav_config names {', '.join(foreign)}: no client is pointed at a foreign host")
    for f, text in files.items():
        open(f"{d}/{f}", "w").write(text)
    sh("openssl", "pkcs12", "-export", "-in", f"{d}/token/tls.pem", "-inkey", f"{d}/token/tls.key", "-passout", "pass:changeit", "-out", f"{d}/token/tls.p12")
    mark = {"hd.stack": name, "hd.tree": tree, "hd.quests": quests, "hd.revision": revision(y), "hd.game": game, "hd.https": https, "hd.http": http, "hd.commit": commit, "hd.owner": f"{owner} {store.pid_start(owner)}" if owner else "",
            "hd.game.yml": y, "hd.given": digest}
    # Its files are copied in, its database a volume: Docker Desktop's bind mounts do not outlive a WSL restart or a replaced file.
    sh("docker", "create", "--name", container(name), *(x for k, v in mark.items() for x in ("--label", f"{k}={v}")), *options, f"server:{tree}")
    for f, into in to.items():
        sh("docker", "cp", "-a", f"{d}/{f}", f"{container(name)}:/app/{into}")
    sh("docker", "start", container(name))
    ready(name)
    if not keep:   # both are read at boot
        columns = sql(name, "select string_agg(column_name, ', ') from information_schema.columns where table_name = 'worlds' "
                            "and is_identity = 'NO' and column_name not in ('id', 'world_id', 'sort_order', 'population')")
        sql(name, REALM)
        sql(name, WORLD.format(c=columns))
        sql(name, "alter table account_characters alter column members set default true")   # every new character a member
    if not keep or commit and sql(name, ORDINARY):   # one of them that logged in meanwhile would be an administrator until its logout
        at = place(container(name))
        sh("docker", "restart", "-t", "-1", container(name))
        ready(name, at)
    return labels(name)


def gone(name: str) -> None:
    """Stopped, so the server saves its players, then removed."""
    if labels(name):
        sh("docker", "stop", "-t", "-1", container(name))
        sh("docker", "rm", container(name))


def down(name: str) -> None:
    room.hold(container(name))
    gone(name)
    sh("docker", "volume", "rm", "-f", container(name))


def copy(old: str, new: str) -> None:
    """A volume's content, exactly, in another."""
    sh("docker", "run", "--rm", "-v", f"{old}:/old:ro", "-v", f"{new}:/new", "postgres:16-alpine", "sh", "-c",
       "find /new -mindepth 1 -delete && cp -a /old/. /new/")


def cut_short(name: str) -> bool:
    """A deploy did not finish: what ran before it still has the name it was given meanwhile."""
    return bool(sh("docker", "ps", "-aq", "-f", f"name=^{container(name)}-before$"))


def put_back(name: str) -> None:
    """What ran before a deploy that did not finish: its database, then its container, whose old name says it is not back yet."""
    c = container(name)
    if not cut_short(name):
        return
    if labels(name):
        sh("docker", "rm", "-f", c)
    copy(f"{c}-before", c)
    sh("docker", "rename", f"{c}-before", c)
    at = place(c)
    sh("docker", "start", c)
    ready(name, at)


def made(repo: str, commit: str, name: str) -> str:
    """The tree of a commit of the server, its images made where they are not, in a worktree of that name which then goes."""
    repo = os.path.expanduser(repo)
    w = os.path.join(repo, ".worktrees", name)
    sh("git", "-C", repo, "worktree", "remove", "--force", w, check=False)
    sh("git", "-C", repo, "worktree", "add", "-q", "--detach", w, commit)
    tree = built(w, commit)
    sh("git", "-C", repo, "worktree", "remove", "--force", w)
    return tree


REVISION = "refs/heads/revision/"   # + a game revision the live server is no longer of: the commit of the server a client of that one is played on


def of_revision(rev: str, name: str) -> str:
    """The tree of the server of that revision, its images made."""
    repo = next(r for r in facts.config().repos.values() if r.server and not r.locked_in)
    if not (at := facts.git(repo.path, "rev-parse", "-q", "--verify", REVISION + rev, ok=(0, 1))):
        raise Failed(f"no server of revision {rev}: live is of another, and {repo.path} has no branch {REVISION.removeprefix('refs/heads/')}{rev}")
    return made(repo.path, at, name)


def deploy(name: str, repo: str, commit: str, ports: list) -> None:
    if cut_short(name):
        with used(name, alone=True):
            put_back(name)
    if running(name) == commit and not behind(name):
        return
    tree = made(repo, commit, f"deploy-{name}")
    if running(name) != commit or outdated(name):
        with used(name, alone=True):   # only the restart waits for the replays on it: what it starts is built
            replace(name, tree, commit, ports)
    link(name, tree)


def replace(name: str, tree: str, commit: str, ports: list) -> None:
    if labels(name):
        sh("docker", "stop", "-t", "-1", container(name))   # its players are saved
        copy(container(name), f"{container(name)}-before")
        sh("docker", "rename", container(name), f"{container(name)}-before")
    try:
        up(name, tree, "", keep=bool(sh("docker", "volume", "ls", "-q", "-f", f"name=^{container(name)}$")), commit=commit, ports=ports)
    except Failed as e:
        put_back(name)
        if not running(name):   # a first deploy: no database is left half made
            down(name)
        raise Failed(f"{commit[:9]} did not get ready, {running(name)[:9] or 'nothing'} runs: {e}")
    if cut_short(name):
        sh("docker", "rm", f"{container(name)}-before")
    sh("docker", "volume", "rm", "-f", f"{container(name)}-before")


def running(name: str) -> str:
    on = sh("docker", "inspect", "-f", "{{.State.Running}}", container(name), check=False) == "true"
    return labels(name).get("hd.commit", "") if on else ""


def outdated(name: str) -> bool:
    """The harness would now give the server that runs something else than it was given: asked of its labels, no image is read."""
    was = labels(name)
    return "hd.given" not in was or was["hd.given"] != given(name, was["hd.game.yml"], was["hd.quests"], was["hd.commit"], was["hd.game"], was["hd.https"], was["hd.http"])[-1]


def behind(name: str) -> str:
    """What a deploy of the commit that runs would change, '' for nothing."""
    return "on an older config" if outdated(name) else "" if linked(name, labels(name)["hd.tree"]) else "without its clientscripts"


def main(a: list) -> int:
    try:
        if a[:1] == ["image"] and len(a) == 2:
            print(f"server:{image(os.path.abspath(a[1]))}")
        elif a[:1] == ["up"] and len(a) in (3, 4) or a[:1] == ["resume"] and len(a) == 2:
            if a[0] == "resume":
                was = labels(a[1])
                if not was:
                    raise Failed(f"no server of {a[1]} runs")
                got = up(a[1], was["hd.tree"], was["hd.quests"], keep=True, owner=hook.claude()[0])
            else:
                got = up(*a[1:], owner=hook.claude()[0])
            print(f"up {a[1]}: game {got['hd.game']} https {got['hd.https']} http {got['hd.http']} revision {got['hd.revision']} tree {got['hd.tree'][:12]}")
        elif a[:1] == ["down"] and len(a) == 2:
            down(a[1])
            print(f"down {a[1]}")
        elif a[:1] == ["deploy"] and len(a) == 7:
            deploy(a[1], a[2], a[3], [int(x) for x in a[4:]])
            print(f"{a[1]} runs {a[3][:9]}")
        elif a[:1] == ["running"] and len(a) == 2:
            commit = running(a[1])
            print(f"{commit} {behind(a[1])}".strip() if commit else "")
        elif a[:1] == ["log"] and len(a) in (2, 3):
            print("\n".join(x for x in logs(a[1]).splitlines() if len(a) == 2 or re.search(a[2], x)))
        else:
            print(__doc__)
            return 2
    except Failed as e:
        print(e)
        return 75
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
