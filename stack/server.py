#!/usr/bin/env python3
"""A test server of one checked tree (docs/ARCHITECTURE.md "Stack").

  stack/server.py image <checkout>            server:<tree> from what ./check built there, as upstream's release bundle
  stack/server.py up <name> <tree> [quests]   server-of-<name> on free ports; quests: respect-progress (default) or assume-completed
  stack/server.py resume <name>               the same again on its database
  stack/server.py down <name>                 gone, its database kept until the next up
  stack/server.py log <name> [regex]
The container's labels are the only record of what runs. exit 0 done · 75 the host's fault or the server's: the last line says
"""
import json
import os
import re
import shutil
import socket
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(os.path.dirname(HERE), "state", "stack")
sys.path.insert(0, HERE)
import issuer  # noqa: E402
import javcheck  # noqa: E402

# Central seeds a dev realm (every login an administrator, xp at 150x): the realm as live, and world 256 beside 255 to switch to.
REALM = "update realms set dev_mode = 0, player_xp_rate_in_hundreds = 100, global_xp_rate_in_hundreds = 100"
WORLD = """insert into worlds (world_id, sort_order, population, {c}) select 256, 1, 0, {c} from worlds
 where world_id = 255 and not exists (select 1 from worlds where world_id = 256)"""


class Failed(Exception):
    pass


def sh(*a, check=True, **k) -> str:
    r = subprocess.run(a, capture_output=True, text=True, **k)
    if check and r.returncode:
        raise Failed(f"{' '.join(a[:3])}: {(r.stderr.strip() or r.stdout.strip())[-400:]}")
    return r.stdout.strip()


def image(checkout: str) -> str:
    """server.jar, game.yml and .data without raw-cache (release-server.yml), and no key or database."""
    if sh("git", "-C", checkout, "status", "--porcelain", "--untracked-files=no", "--", ".", ":!.data"):
        raise Failed(f"{checkout} has changes no tree holds")
    tree = sh("git", "-C", checkout, "rev-parse", "HEAD^{tree}")
    tag = f"server:{tree}"
    if sh("docker", "images", "-q", tag):
        return tree
    jar = os.path.join(checkout, "server/app/build/libs/server.jar")
    if not os.path.exists(jar):
        raise Failed(f"no {jar}: ./check builds it")
    with_ = os.path.join(checkout, "build", "image")
    shutil.rmtree(with_, ignore_errors=True)
    os.makedirs(with_)
    try:
        shutil.copy(jar, with_)
        shutil.copy(os.path.join(checkout, "game.example.yml"), os.path.join(with_, "game.yml"))
        no = {"raw-cache", "postgres", "client.key", "game.key"}
        data = os.path.join(checkout, ".data")
        shutil.copytree(data, os.path.join(with_, ".data"), ignore=lambda d, names: no & set(names) if d == data else ())
        sh("docker", "build", "-q", "--label", f"hd.tree={tree}", "-f", os.path.join(HERE, "Dockerfile"), "-t", tag, with_)
    finally:
        shutil.rmtree(with_, ignore_errors=True)
    return tree


def container(name: str) -> str:
    return f"server-of-{name}"


def labels(name: str) -> dict:
    out = sh("docker", "inspect", "-f", "{{json .Config.Labels}}", container(name), check=False)
    return json.loads(out) if out else {}


def logs(name: str) -> str:
    return subprocess.run(["docker", "logs", container(name)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace").stdout


def ready(name: str, since: str = "") -> None:
    """Until "Server ready in" of the container's present start, or it has died: a dead main thread can leave the process alive."""
    c = container(name)
    start = sh("docker", "inspect", "-f", "{{.State.StartedAt}}", c)
    if start == since:
        raise Failed(f"{c} was not started again")
    p = subprocess.Popen(["docker", "logs", "-f", "--since", start, c], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    last = ""
    try:
        for line in p.stdout:
            if "Server ready in" in line:
                return
            last = line.strip() or last
            if 'Exception in thread "main"' in line:
                break
    finally:
        p.kill()
        p.wait()
        p.stdout.close()
    raise Failed(f"{c} did not get ready: {last[:300]}")


def sql(name: str, statement: str) -> str:
    log = logs(name)
    port = re.findall(r"jdbc:postgresql://localhost:(\d+)", log)[-1]
    return sh("docker", "run", "--rm", "--network", f"container:{container(name)}", "postgres:16-alpine", "psql", "-h", "127.0.0.1", "-p", port,
              "-U", "postgres", "-d", "postgres", "-v", "ON_ERROR_STOP=1", "-tAqc", statement)


def free_ports(n: int) -> list:
    held = [socket.socket() for _ in range(n)]
    try:
        for s in held:
            s.bind(("127.0.0.1", 0))
        return [s.getsockname()[1] for s in held]
    finally:
        for s in held:
            s.close()


def game_yml(tree: str, quests: str, token: str) -> str:
    """The image's, with the quest mode, no idle logout (a run's client idles while its agent reads) and the sign-in's secret."""
    y = sh("docker", "run", "--rm", "--entrypoint", "cat", f"server:{tree}", "/app/game.yml")
    y, n = re.subn(r'(?ms)^(  quest-requirements:.*?^    mode: *)"[^"]*"', rf'\1"{quests}"', y, count=1)
    if n != 1:
        raise Failed("game.yml has no quest-requirements mode")
    y, n = re.subn(r"(?m)^central:$", "central:\n  http-port: 9090", y, count=1)   # the port upstream's test server serves
    if n != 1:
        raise Failed("game.yml has no central block")
    return re.sub(r"(?m)^( *idle-logout: *)\S+", r"\1false", y) + "\n" + token + "\n"


def jav_config(rev: str, https: int) -> str:
    """Every client's, served by the game's own Central. A desktop takes params 11 and 22 to https, the APK as written."""
    base, plain = f"https://127.0.0.1:{https}", f"http://127.0.0.1:{https}/"
    text = open(os.path.join(HERE, "jav_config.ws.template")).read()
    for k, v in {"HTTP_BASE": base, "REVISION": rev, "WORLD_HOST": "127.0.0.1", "WORLD_ID": "255", "WORLD_FLAGS": "1", "MEMBERS_WORLD": "true"}.items():
        text = text.replace("{{%s}}" % k, v)
    text = re.sub(r"(?m)^param=(11|20|22|28)=.*$", rf"param=\1={plain}", text)
    return re.sub(r"(?m)^param=17=.*$", f"param=17={base}/worldslist.ws", text)


def keys(d: str) -> None:
    if not os.path.exists(f"{d}/client.key"):
        sh("openssl", "genpkey", "-algorithm", "RSA", "-pkeyopt", "rsa_keygen_bits:1024", "-out", f"{d}/game.key")
        n = sh("openssl", "rsa", "-noout", "-modulus", "-in", f"{d}/game.key").split("=")[1].lower()
        open(f"{d}/client.key", "w").write(f"Exponent: 10001\nModulus: {n}")


def up(name: str, tree: str, quests: str = "respect-progress", keep: bool = False) -> dict:
    if quests not in ("respect-progress", "assume-completed"):
        raise Failed(f'quests "{quests}": respect-progress or assume-completed')
    if not sh("docker", "images", "-q", f"server:{tree}"):
        raise Failed(f"no image server:{tree}: stack/server.py image <checkout>")
    down(name)
    d = os.path.join(STATE, name)
    if not keep:
        shutil.rmtree(d, ignore_errors=True)
    os.makedirs(f"{d}/postgres", mode=0o700, exist_ok=True)
    keys(d)
    yml = game_yml(tree, quests, issuer.key(f"{d}/token"))
    open(f"{d}/game.yml", "w").write(yml)
    sh("openssl", "pkcs12", "-export", "-in", f"{d}/token/tls.pem", "-inkey", f"{d}/token/tls.key", "-passout", "pass:changeit", "-out", f"{d}/token/tls.p12")
    rev = re.search(r"(?m)^revision: *(\d+)", yml)[1]
    game, https, http = free_ports(3)
    jav = jav_config(rev, https)
    foreign = javcheck.foreign(jav)
    if foreign:
        raise Failed(f"jav_config names {', '.join(foreign)}: no client is pointed at a foreign host")
    open(f"{d}/jav_config.ws", "w").write(jav)
    mark = {"hd.stack": name, "hd.tree": tree, "hd.quests": quests, "hd.revision": rev, "hd.game": game, "hd.https": https, "hd.http": http}
    sh("docker", "run", "-d", "--name", container(name), "--cpus=4", "--memory=4g",
       *(x for k, v in mark.items() for x in ("--label", f"{k}={v}")),
       "-p", f"127.0.0.1:{game}:43594", "-p", f"127.0.0.1:{https}:8443", "-p", f"127.0.0.1:{http}:9090",
       "-v", f"{d}/postgres:/app/.data/postgres", "-v", f"{d}/game.key:/app/.data/game.key:ro", "-v", f"{d}/client.key:/app/.data/client.key:ro",
       "-v", f"{d}/game.yml:/app/game.yml:ro", "-v", f"{d}/jav_config.ws:/app/jav_config.ws:ro", "-v", f"{d}/token/tls.p12:/app/.data/central-tls.p12:ro",
       "-e", f"OPENRUNE_SIGN_IN_TOKEN_SECRET={open(f'{d}/token/secret').read()}", "-e", "OPENRUNE_HTTP_TLS_PORT=8443",
       "-e", "OPENRUNE_HTTP_TLS_KEYSTORE=/app/.data/central-tls.p12", "-e", "OPENRUNE_HTTP_TLS_KEYSTORE_PASSWORD=changeit",
       "-e", "OPENRUNE_JAV_CONFIG_URL_TEMPLATE=file:///app/jav_config.ws", f"server:{tree}")
    ready(name)
    if not keep:   # both are read at boot
        columns = sql(name, "select string_agg(column_name, ', ') from information_schema.columns where table_name = 'worlds' "
                            "and is_identity = 'NO' and column_name not in ('id', 'world_id', 'sort_order', 'population')")
        sql(name, REALM)
        sql(name, WORLD.format(c=columns))
        sql(name, "alter table account_characters alter column members set default true")   # every new character a member
        was = sh("docker", "inspect", "-f", "{{.State.StartedAt}}", container(name))
        sh("docker", "restart", container(name))
        ready(name, was)
    return labels(name)


def down(name: str) -> None:
    """Stopped, so the server saves its players, then removed."""
    if labels(name):
        sh("docker", "stop", "-t", "-1", container(name))
        sh("docker", "rm", container(name))


def main(a: list) -> int:
    try:
        if a[:1] == ["image"] and len(a) == 2:
            print(f"server:{image(os.path.abspath(a[1]))}")
        elif a[:1] == ["up"] and len(a) in (3, 4) or a[:1] == ["resume"] and len(a) == 2:
            if a[0] == "resume":
                was = labels(a[1])
                if not was:
                    raise Failed(f"no server of {a[1]} runs")
                got = up(a[1], was["hd.tree"], was["hd.quests"], keep=True)
            else:
                got = up(*a[1:])
            print(f"up {a[1]}: game {got['hd.game']} https {got['hd.https']} http {got['hd.http']} revision {got['hd.revision']} tree {got['hd.tree'][:12]}")
        elif a[:1] == ["down"] and len(a) == 2:
            down(a[1])
            print(f"down {a[1]}")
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
