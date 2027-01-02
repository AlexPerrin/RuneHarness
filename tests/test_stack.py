"""The server's bring-up, where it needs no docker (REQUIREMENTS H5, H8)."""
import base64
import contextlib
import glob
import io
import itertools
import json
import re
import shutil
import subprocess
import os
import sys
import tempfile
import threading
import time
import unittest
import urllib.parse
from types import SimpleNamespace
from unittest import mock
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "stack"))
import ab  # noqa: E402
import desktop  # noqa: E402
import facts  # noqa: E402
import javcheck  # noqa: E402
import land  # noqa: E402
import library  # noqa: E402
import mobile  # noqa: E402
import replay  # noqa: E402
import verify  # noqa: E402
import server  # noqa: E402
from tests.sandbox import ContainerLog  # noqa: E402
from tests.test_bridge import bridge  # noqa: E402

PLUGIN = """
import com.sun.net.httpserver.*;
import java.net.InetSocketAddress;
public class Plugin {   // as the devtools plugin: a server on its port that answers whoever reaches it
    public static void main(String[] a) throws Exception {
        HttpServer s = HttpServer.create(new InetSocketAddress("127.0.0.1", Integer.parseInt(a[0])), 0);
        s.createContext("/mcp", x -> {
            byte[] said = "{\\"id\\":1,\\"result\\":{\\"content\\":[{\\"type\\":\\"text\\",\\"text\\":\\"acted\\"}]}}".getBytes();
            x.getRequestBody().readAllBytes();
            x.sendResponseHeaders(200, said.length);
            x.getResponseBody().write(said);
            x.close();
        });
        s.start();
        System.out.println("up " + DevtoolsOwner.waits(a[1]));
    }
}
"""



def PROMISED(**kw):
    """A replay on a machine with memory for all."""
    return mock.patch.multiple(replay.memory, **{"promised": lambda *_, **__: contextlib.nullcontext("its promise"), "unpromised": lambda *_: 99, "owe": lambda *_: None, "shorter": lambda *_: "", **kw})


def transcriber(list_: str, refused="", ends="", none=False) -> str:
    """What stack/Transcriber.java says of the recordings that file names, each decoded to what it holds; refused, ends: the login it does not decode, or whose decoding ends its JVM; none: no JVM started."""
    said = []
    for i, line in enumerate([] if none else open(list_).read().splitlines()):
        at = os.path.join(os.path.dirname(list_), "home/.rsprox/binary", line.removesuffix(".bin"))
        said.append(f"recording {i} at")
        if os.path.basename(at) == ends:
            break
        if os.path.basename(at) == refused:
            said.append(f"recording {i} refused too short")
            continue
        shutil.copy(f"{at}.bin", f"{at}.txt")
        said.append(f"recording {i} decoded")
    return "\n".join(said)


class Stack(unittest.TestCase):
    def test_the_clients_config_names_this_machine_alone_and_leaves_no_placeholder(self):
        got = server.jav_config("243", 41000, 42000)
        self.assertEqual([], javcheck.foreign(got))
        self.assertNotIn("{{", got)

    def test_a_mobile_reaches_the_world_list_its_config_names(self):   # it asked for it over TLS on a port that answers plain: a start with a world picked had no end
        on, reversed_ = {"hd.game": "40000", "hd.https": "41000", "hd.http": "42000"}, {}

        def adb(*a):
            if a[0] == "reverse" and a[1] != "--list":
                reversed_[a[1]] = a[2]
            return "Success" if a[0] == "install" else "\n".join(f"{k} {v}" for k, v in reversed_.items())
        with tempfile.TemporaryDirectory() as d, mock.patch.multiple(mobile, win=str, plugins=mock.DEFAULT, packaged=lambda apk: "org.example.app"):
            mobile.install(d, adb, "client.apk", on)
        scheme, port = re.search(r"(?m)^param=17=(\w+)://127\.0\.0\.1:(\d+)/worldslist\.ws$", server.jav_config("243", 41000, 42000)).groups()
        self.assertEqual(("http", "tcp:42000"), (scheme, reversed_.get(f"tcp:{port}")))
        self.assertEqual("42000", port)   # a desktop has no reverse: the port is the one the server publishes its plain http on

    def test_a_phone_runs_the_app_its_apk_names_until_it_is_stopped(self):
        on = {"hd.game": "40000", "hd.https": "41000", "hd.http": "42000", "hd.revision": "243"}
        with tempfile.TemporaryDirectory() as t:
            os.makedirs(d := f"{t}/phone"); os.makedirs(f"{t}/sdk/build-tools/36.0.0")
            open(aapt2 := f"{t}/sdk/build-tools/36.0.0/aapt2.exe", "w").write('#!/bin/sh\n[ "$1 $2" = "dump packagename" ] && cat "$3"\n')
            os.chmod(aapt2, 0o755)
            with mock.patch.multiple(mobile, SDK=f"{t}/sdk", win=str, directory=lambda *a: d, end=lambda d: None, sign_in=lambda d, adb, *a, **k: mobile.package(d)), \
                    mock.patch.object(mobile.server, "labels", return_value=on):
                for app in "org.example.one", "org.example.two":
                    said, maps, there = [], [], sorted(os.path.basename(j) for j in (*mobile.PLUGINS, "devtools.jar"))

                    def adb(*a):
                        said.append(" ".join(a))
                        if a[0] == "reverse":
                            maps.append(" ".join(a[1:]))
                            return "\n".join(maps)
                        return "\n".join(there) if "ls" in a else "Success"
                    open(f"{t}/client.apk", "w").write(app)
                    mobile.install(d, adb, f"{t}/client.apk", on)
                    self.assertIn(f"/sdcard/Android/data/{app}/files/plugins/devtools.jar", said[-3])
                    open(f"{t}/client.apk", "w").write("org.example.later")   # a landing's: the phone runs the one it was given
                    open(f"{d}/serial", "w").write("emulator-5560")
                    with mock.patch.object(mobile.mobile_login, "device", return_value=adb):
                        self.assertEqual(("emulator-5560", app), mobile.again("x"))
                    self.assertIn(f"shell pm clear {app}", said)
                    mobile.stop("x", keep=True)
                    self.assertRaisesRegex(mobile.Failed, "start it again", mobile.package, d)
                open(f"{t}/client.apk", "w").write("error: failed opening zip")
                self.assertRaisesRegex(mobile.Failed, "names no package", mobile.install, d, adb, f"{t}/client.apk", on)

    def test_an_accounts_password_is_told_by_the_secret_of_the_state_alone(self):
        """It was the account's name, a hash of the server's: whoever had the repo could sign in as an administrator of the live server."""
        posted, made = [], {}

        def central(path, form, **_):
            if path == "/oauth2/auth":
                posted.append({k: v for k, (v,) in urllib.parse.parse_qs((form or b"").decode()).items()})
            token = f"a.{base64.urlsafe_b64encode(json.dumps({'exp': 1}).encode()).decode()}.c"
            return json.dumps([{"accountId": 1}] if path.endswith("/accounts") else {"id_token": token, "access_token": "", "refresh_token": "", "expires_in": 1, "sessionId": "s"}).encode()

        class Opener:
            def open(self, r):
                got = io.BytesIO(central(urllib.parse.urlsplit(r.full_url).path, r.data))
                got.headers = {"Location": "http://127.0.0.1/cb?code=1"}
                return got
        for state in "one", "two":
            with tempfile.TemporaryDirectory() as d, mock.patch.object(server.store, "STATE", f"{d}/state"), mock.patch.object(desktop.ssl, "create_default_context"), \
                    mock.patch.object(desktop.urllib.request, "build_opener", lambda *a: Opener()), \
                    mock.patch.object(mobile.mobile_login, "central", lambda port, path, body, **_: (302 if path == "/oauth2/auth" else 200, "app:/cb?code=1", central(path, body))):
                names = [desktop.account_of("live", "1", True), desktop.account_of("live", "1", False), mobile.mobile_login.Login(None, "", "live", "1", "").name]
                posted.clear()
                desktop.sign_in(d, "1", names[0])
                desktop.sign_in(d, "1", names[1])
                mobile.mobile_login.auth_state("1", names[2])
                self.assertEqual((names, 0o600, ["accounts.secret"]), ([p["username"] for p in posted], os.stat(f"{d}/state/accounts.secret").st_mode & 0o777, os.listdir(f"{d}/state")))
                for p in posted:
                    self.assertRegex(p["password"], "^[0-9a-f]{32}$")
                    self.assertNotIn(p["username"], p["password"])
                    self.assertRegex(p["username"], "^h[0-9]{9}(1|m)$")
                made[state] = {x for p in posted for x in (p["username"], p["password"])}
                self.assertEqual(names[0], desktop.account_of("live", "1", True))   # the secret is made once
        self.assertEqual((6, 6, set()), (len(made["one"]), len(made["two"]), made["one"] & made["two"]))

    def test_a_deploy_leaves_no_administrator_of_the_harness_s_making_on_the_database_it_keeps(self):
        acts, left = [], ["h0123456789", "h2b9e57c3em", "h1234567891", "someone"]

        def sql(name, statement):
            if statement == server.ORDINARY:
                acts.append("ordinary")
                gone = [a for a in left if re.search(re.search(r"~ '(.*)'", statement)[1], a)]
                left[:] = [a for a in left if a not in gone]
                return "\n".join(gone)
            return ""
        with tempfile.TemporaryDirectory() as d, mock.patch.multiple(server, STATE=d, sql=sql, labels=lambda name: {}, place=lambda c: "a line", ready=lambda name, *at: acts.append("ready"),
                                                                     sh=lambda *a, **k: acts.append(a[1]) or ("revision: 243\ncentral:\n" if "cat" in a else "x"),
                                                                     keys=lambda d: None, game_yml=lambda *a: ""), mock.patch.object(server.room, "hold"):
            for want in (["ready", "ordinary", "restart", "ready"], ["ready", "ordinary"]):   # one that logged in before it was ordinary is out, and nothing restarts for none
                acts.clear()
                server.up("live", "tree", "", keep=True, commit="c1", ports=[1, 2, 3])
                self.assertEqual((want, ["someone"]), ([a for a in acts if a in ("ready", "ordinary", "restart")], left))
            acts.clear()
            server.up("x", "tree", keep=True)   # a test's server again on its database: its administrators stay
            self.assertNotIn("ordinary", acts)

    def test_a_place_in_a_servers_log_holds_over_a_clock_set_back_a_restart_and_a_long_log(self):
        log = ContainerLog()
        with mock.patch.object(server.subprocess, "run", log.docker):
            self.assertEqual("", server.place("c"))
            log.say("first")
            self.assertIn("first", server.after("c", ""))
            at = server.place("c")
            self.assertEqual("", server.after("c", at))
            log.clock -= 60
            log.say("a restart's")   # its log goes on
            self.assertRegex(server.after("c", at), r"^\S+ a restart's\n$")
            for _ in range(5000):
                log.say("more")
            self.assertEqual(5001, server.after("c", at).count("\n"))
            at = server.place("c")
            log.say("last")
            log.read.clear()
            self.assertIn("last", server.after("c", at))
            self.assertEqual(["256"], log.read)
            log.lines.clear()
            log.say("a new container's")
            self.assertIn("a new container's", server.after("c", at))

    def test_a_server_is_ready_by_its_present_start_alone_or_has_died(self):
        log, ready = ContainerLog(), "Server ready in 9 s"
        with mock.patch.object(server.subprocess, "run", log.docker), mock.patch.object(server.time, "sleep") as sleep:
            log.say(ready)
            at = server.place("server-of-x")
            log.clock -= 60
            sleep.side_effect = lambda s: log.say(ready)
            server.ready("x", at)
            sleep.assert_called_once()
            for last, log.up in (('Exception in thread "main" x', True), ("no port", False)):
                at = server.place("server-of-x")
                log.say(last)
                with self.assertRaisesRegex(server.Failed, f"did not get ready: .*{last}"):
                    server.ready("x", at)

    def test_an_administrators_desktop_begun_again_is_one(self):   # a deploy since its start took its rights
        with tempfile.TemporaryDirectory() as desk, mock.patch.object(desktop, "DESK", desk), mock.patch.object(desktop.server, "sql", return_value="1") as sql, \
                mock.patch.multiple(desktop.desktop_login, there=lambda port: True, seen=lambda *a: {"camera": {}}, call=lambda *a, **k: "",
                                    act=lambda port, what: sql.reset_mock() or "LOGIN_SCREEN" if what == "logout" else "LOGGED_IN"):
            os.makedirs(f"{desk}/run/1")
            for f, text in (("owner", "v10:live 0 0 "), ("account", "h1"), ("first", '{"camera": {}}')):
                open(f"{desk}/run/1/{f}", "w").write(text)
            for admin in True, False:
                desktop.again("live", "7780-k", admin)
                self.assertEqual(admin, any("ADMINISTRATOR" in c.args[1] for c in sql.call_args_list))

    def test_a_server_has_one_key_pair_until_its_state_goes(self):
        with tempfile.TemporaryDirectory() as d:
            server.keys(d)
            first = open(f"{d}/client.key").read()
            server.keys(d)
            self.assertEqual(first, open(f"{d}/client.key").read())
            self.assertRegex(first, r"^Exponent: 10001\nModulus: [0-9a-f]{256}$")

    def test_a_deployed_server_is_given_what_the_harness_writes_now_and_restarts_for_nothing_else(self):   # a landed jav_config.ws reached live at the next server commit alone
        on, volumes, acts, real = {}, {}, [], server.sh   # name: {labels, up}, name: content

        def docker(*a, check=True, **k):
            if a[0] != "docker":
                return "" if a[0] == "git" else real(*a, check=check, **k)
            what, last = a[1], a[-1]
            if what in ("create", "start", "stop", "rename", "restart") or a[1:3] == ("volume", "rm"):
                acts.append(what)
            if what == "inspect":
                c = on.get(last)
                return "" if not c else json.dumps(c["labels"]) if "Labels" in a[3] else str(c["up"]).lower()
            if what == "create":
                on[a[3]] = {"labels": dict(a[i + 1].split("=", 1) for i, x in enumerate(a) if x == "--label"), "up": False}
                volumes.setdefault(a[3], "new")
            elif what in ("start", "stop"):
                on[last]["up"] = what == "start"
            elif what == "rename":
                on[last] = on.pop(a[2])
            elif what == "rm":
                on.pop(last)
            elif what == "ps":
                return "id" if a[-1][6:-1] in on else ""
            elif a[1:3] == ("volume", "ls"):
                return "id" if a[-1][6:-1] in volumes else ""
            elif a[1:3] == ("volume", "rm"):
                volumes.pop(last, None)
            elif what == "run" and "cat" in a:
                return "revision: 243\ncentral:\n  x: 1"
            elif what == "run" and any(x.endswith(":/old:ro") for x in a):
                old, new = (x.split(":")[0] for x in a if ":/old" in x or ":/new" in x)
                volumes[new] = volumes[old]
            return "image" if what == "images" else ""

        def said():
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(0, server.main(["running", "x"]))
            return out.getvalue().strip()
        deploy = lambda: server.deploy("x", "/repo", "c1", [1, 2, 3])
        jav, yml, given = server.jav_config, server.game_yml, server.given

        def options(*a):
            files, to, had, _ = given(*a)
            return files, to, had + ["-e", "NEW=1"], "the digest of these"
        with tempfile.TemporaryDirectory() as d, mock.patch.multiple(server, sh=docker, STATE=f"{d}/stack", built=lambda *a: tree, place=lambda c: "a line", ready=lambda *a: None, sql=lambda *a: ""), \
                mock.patch.object(server.room, "hold"), mock.patch.object(server.store, "STATE", d):
            tree = "tree"
            os.makedirs(server.scripts("tree"))
            os.makedirs(server.scripts("next"))
            deploy()
            volumes["server-of-x"] = "players"
            self.assertEqual("c1", said())
            acts.clear()
            deploy()
            self.assertEqual([], acts)
            for changed in ({"jav_config": lambda *a: jav(*a) + "param=99=1\n"}, {"game_yml": lambda *a: yml(*a) + "new: 1\n"}, {"given": options}):
                with self.subTest(changed=list(changed)), mock.patch.multiple(server, **changed):
                    self.assertEqual("c1 on an older config", said())
                    with mock.patch.object(server, "ready", side_effect=[server.Failed("dead"), None]):   # the new one dies, the one before gets ready
                        self.assertRaisesRegex(server.Failed, "c1 did not get ready, c1 runs: dead", deploy)
                    self.assertEqual(("c1 on an older config", {"server-of-x": "players"}), (said(), {k: v for k, v in volumes.items() if not k.endswith("-before")}))
                    deploy()
                    self.assertEqual(("c1", {"server-of-x": "players"}, ["server-of-x"]), (said(), volumes, list(on)))
                    acts.clear()
                    deploy()
                    self.assertEqual([], acts)
            deploy()   # as given with nothing changed
            at = server.scripts("x")
            self.assertEqual("tree", os.readlink(at))
            os.remove(at)   # one deployed before its scripts were kept: they come, and nothing restarts
            self.assertEqual("c1 without its clientscripts", said())
            acts.clear()
            deploy()
            self.assertEqual(("c1", "tree", []), (said(), os.readlink(at), acts))
            tree = "next"
            with mock.patch.object(server, "ready", side_effect=[server.Failed("dead"), None]):
                self.assertRaises(server.Failed, server.deploy, "x", "/repo", "c2", [1, 2, 3])
            self.assertEqual(("c1", "tree"), (said(), os.readlink(at)))   # the scripts are of what runs
            server.deploy("x", "/repo", "c2", [1, 2, 3])
            self.assertEqual(("c2", "next"), (said(), os.readlink(at)))
            del on["server-of-x"]["labels"]["hd.given"]   # one deployed before the label was
            self.assertEqual("c2 on an older config", said())

    def test_a_tree_is_packed_with_the_lookups_built_from_it(self):   # fault 855: osrs-mcp ran old jars over an old revision's data
        with tempfile.TemporaryDirectory() as d:
            for f in ("server/app/build/libs/server.jar", "tools/osrs-mcp/build/distributions/osrs-mcp-0.0.1.tar", "game.example.yml", ".data/cache/LIVE/x", ".data/game.key"):
                os.makedirs(os.path.dirname(f"{d}/{f}"), exist_ok=True)
                open(f"{d}/{f}", "w").write(f)
            packer, pack = f"{d}/build/check/data/OpenRune/cs2", f"{d}/content/quest/pack/cs2/script"
            for f in (f"{packer}/.prelude/enum.cs2", f"{packer}/script/[proc,stock].cs2", f"{packer}/.backup/[proc,ours].cs2", f"{pack}/[proc,ours].cs2", f"{d}/content/loose.cs2"):
                os.makedirs(os.path.dirname(f), exist_ok=True)
                open(f, "w").write(f)
            open(f"{packer}/neptune.toml", "w").write(f'sources = [".prelude/", "script/", "{pack}/", "{d}/content/loose.cs2"]\n')
            images, held = {"server:old"}, {}

            def sh(*a, **k):
                if a[0] == "git":
                    return tree if "rev-parse" in a else ""
                if a[1] == "images":
                    return "id" if a[-1] in images else ""
                tag = a[a.index("-t") + 1]
                images.add(tag)
                held[tag] = sorted(os.path.relpath(os.path.join(p, f), a[-1]) for p, _, fs in os.walk(a[-1]) for f in fs), a
                return ""
            with mock.patch.object(server, "sh", sh), mock.patch.object(server.store, "STATE", f"{d}/state"), mock.patch.object(server.room, "_held", None):
                tree = "new"
                server.image(d)
                self.assertEqual([".data/cache/LIVE/x", "game.yml", "server.jar"], held["server:new"][0])   # no key, and no lookups in the server's
                self.assertIn("osrs-mcp.tar", held["osrs-mcp:new"][0])
                self.assertIn("TREE=new", held["osrs-mcp:new"][1])
                with open(held["osrs-mcp:new"][1][held["osrs-mcp:new"][1].index("-f") + 1]) as f:   # a session's start downloads nothing
                    self.assertRegex(f.read(), r"(?m)^ENV .*\bOSRS_MCP_OFFLINE=1\b")
                kept = server.scripts("new")
                self.assertEqual(["[proc,ours].cs2", "[proc,stock].cs2", "loose.cs2"], sorted(os.listdir(kept)))
                self.assertEqual(f"{pack}/[proc,ours].cs2", open(f"{kept}/[proc,ours].cs2").read())   # the pack's, not the stock one it replaces
                held.clear()
                server.image(d)
                self.assertEqual({}, held)   # nothing is packed twice
                shutil.rmtree(kept)          # nor for the scripts alone, which come back
                server.image(d)
                self.assertEqual(({}, 3), (held, len(os.listdir(kept))))
                tree = "old"                 # a server packed without its lookups gets them, and stays as it is
                server.built(d, "base")
                self.assertEqual(["osrs-mcp:old"], list(held))
                os.remove(f"{d}/tools/osrs-mcp/build/distributions/osrs-mcp-0.0.1.tar")
                tree = "none"
                self.assertRaisesRegex(server.Failed, "no osrs-mcp in", server.image, d)

    def test_a_librarys_failed_build_names_what_fails_and_a_hosts_fault_names_nothing(self):
        for out, want in (("e: file:///w/A.kt:3:1 Unresolved reference\n> Task :a:compileKotlin FAILED\n", ["FAIL build/compile /w/A.kt:3:1 Unresolved reference"]),
                          ("SignInTest > a forged id is refused() FAILED\n> Task :a:test FAILED\n", ["FAIL test/SignInTest SignInTest > a forged id is refused() fails"]),
                          ("> Task :a:jar FAILED\n", ["FAIL build/a/jar the task fails"]),
                          ("Could not GET 'https://x'. 429\n> Task :a:jar FAILED\n", []), ("killed", [])):
            self.assertEqual(want, library.fails(out))

    def test_the_rsprot_a_tree_names_is_published_from_its_tag(self):
        with tempfile.TemporaryDirectory() as d:
            env = {**os.environ, "RSPROT": f"{d}/clone", "OPENRUNE_CHECK_CACHE": f"{d}/kept", "GIT_CONFIG_GLOBAL": "/dev/null",
                   **{f"GIT_{x}_{y}": "a@b" for x in ("AUTHOR", "COMMITTER") for y in ("NAME", "EMAIL")}}
            git = lambda *a: subprocess.run(["git", "-C", f"{d}/fork", *a], env=env, check=True, capture_output=True)
            os.makedirs(f"{d}/fork/protocol/osrs-7/osrs-7-android"); os.makedirs(f"{d}/tree/gradle")
            git("init", "-q")
            open(f"{d}/fork/protocol/osrs-7/osrs-7-android/build.gradle.kts", "w").close()

            def module(version, does, tag=""):
                open(f"{d}/fork/build.gradle.kts", "w").write(f'allprojects {{\n    version = "{version}"\n}}\n')
                open(f"{d}/fork/gradlew", "w").write(f'echo "$@" >> {d}/ran\nfor a; do case $a in -Dmaven.repo.local=*) m2=${{a#*=}} ;; esac; done\nmkdir -p $m2/net; echo {version} > $m2/net/version\n{does}\n')
                git("add", "-A"); git("commit", "-q", "-m", version); git("tag", f"android-{tag or version}")

            def names(version, ours=True):
                open(f"{d}/tree/settings.gradle.kts", "w").write('maven { url = uri(".m2-rsprot") }' if ours else "")
                open(f"{d}/tree/gradle/libs.versions.toml", "w").write(f'rsprot = "{version}"\nrsprot-android = {{ module = "net.rsprot:osrs-7-android", version.ref = "rsprot" }}\n')
                r = subprocess.run([sys.executable, library.__file__, "rsprot"], cwd=f"{d}/tree", env=env, capture_output=True, text=True)
                return r.returncode, r.stdout
            kept = lambda: sorted(os.listdir(f"{d}/kept/rsprot")) if os.path.isdir(f"{d}/kept/rsprot") else []
            module("1.1", "")
            subprocess.run(["git", "clone", "-q", "-o", "fork", f"{d}/fork", f"{d}/clone"], env=env, check=True)
            self.assertEqual((0, ""), names("9.9", ours=False))   # upstream's tree takes none of ours
            self.assertEqual((0, ""), names("1.1"))
            self.assertEqual("1.1\n", open(f"{d}/kept/rsprot/1.1/net/version").read())
            self.assertIn(":protocol:osrs-7:osrs-7-android:publishToMavenLocal", open(f"{d}/ran").read())
            self.assertEqual((0, ""), names("1.1"))
            self.assertEqual(1, len(open(f"{d}/ran").readlines()))   # not built again
            module("1.2", "")   # tagged on the fork after the clone was made
            self.assertEqual((0, ""), names("1.2"))
            module("1.3", "echo 'e: file:///w/A.kt:3:1 Unresolved reference'; exit 1")
            code, said = names("1.3")
            self.assertEqual((1, True), (code, "FAIL build/compile /w/A.kt:3:1" in said))
            module("1.4", "echo 'No space left on device'; exit 1")
            self.assertEqual(75, names("1.4")[0])
            module("1.5", "", tag="1.6")
            for version in ("1.6", "1.7"):   # its commit states another; no tag names it
                code, said = names(version)
                self.assertEqual((1, True), (code, said.startswith("FAIL build/rsprot ")), said)
            os.rename(f"{d}/fork", f"{d}/away")
            code, said = names("1.8")
            self.assertEqual((75, False), (code, "FAIL" in said))
            self.assertEqual(["1.1", "1.2"], kept())   # whole, or nothing of it

    def test_the_server_is_checked_after_the_rsprot_it_names_is_there(self):
        server = facts.config(os.path.join(os.path.dirname(os.path.dirname(library.__file__)), "hd.yaml")).repos["fork"]
        said = land.checking(server, "abc")
        self.assertRegex(said, r"library\.py\" rsprot && \./check --base abc$")

    def test_the_jars_a_desktops_start_patches_are_not_kept_for_the_next(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(desktop, "DESK", f"{d}/desk"), mock.patch.object(desktop, "copy") as copy:
            os.makedirs(f"{d}/home/.runelite/repository2")
            desktop.keep(f"{d}/home")
            (src, dst, *flags), = [c.args for c in copy.call_args_list]
            self.assertEqual((f"{d}/home/.runelite/repository2", f"{d}/desk/home/.runelite/repository2"), (src, dst))
            self.assertIn(desktop.PATCHED, flags[flags.index("/XF"):])   # one set a start, never removed: the template grew to 13 GB

    def test_a_desktops_connection_to_a_jagex_address_is_seen_and_no_other(self):
        netstat = ("  TCP    10.0.0.2:1  203.0.113.7:443  ESTABLISHED  11\n"    # its own, to Jagex
                   "  TCP    10.0.0.2:2  203.0.113.7:443  ESTABLISHED  99\n"    # another program's
                   "  TCP    10.0.0.2:3  198.51.100.1:443  ESTABLISHED  11\n")
        with mock.patch.object(desktop, "marked", return_value=["11"]), mock.patch.object(desktop, "windows", return_value=netstat), \
                mock.patch.object(desktop.socket, "getaddrinfo", return_value=[(0, 0, 0, "", ("203.0.113.7", 443))]):
            self.assertEqual(["203.0.113.7:443"], desktop.foreign("1"))

    def test_the_phone_every_start_resumes_is_made_once_for_each_emulator(self):
        with tempfile.TemporaryDirectory() as t:
            os.makedirs(f"{t}/sdk/emulator"); os.makedirs(f"{t}/avd/Agent_Lite.avd"); d = f"{t}/run"; os.makedirs(d)
            open(f"{t}/avd/Agent_Lite.avd/config.ini", "w").write("AvdId=Agent_Lite")
            open(f"{t}/avd/Agent_Lite.ini", "w").write("path=C:\\\\Agent_Lite.avd")
            made, says = [], ["Saving snapshot 'default_boot' took 1862 ms"]

            def copy(src, dst, *flags):
                shutil.copytree(src, dst)

            def emulator(d, dns, avd, lock, *flags):
                made.append(avd)
                open(f"{d}/emulator.log", "w").write(says[0])
                open(f"{d}/emulator.pid", "w").write("77")
                open(f"{d}/launcher", "w").close()
                return lambda *a: ""
            with mock.patch.multiple(mobile, SDK=f"{t}/sdk", AVDS=f"{t}/avd", copy=copy, emulator=emulator, settled=lambda *a: None, listening=lambda: set(), windows=lambda *a, **k: ""), \
                    contextlib.redirect_stderr(io.StringIO()):
                open(f"{t}/sdk/emulator/source.properties", "w").write("Pkg.BuildId=1")
                one = mobile.prepared(d, "", None)
                self.assertEqual((one, [one]), (mobile.prepared(d, "", None), made))
                self.assertIn(one, open(f"{t}/avd/{one}.ini").read() + open(f"{t}/avd/{one}.avd/config.ini").read())
                open(f"{t}/sdk/emulator/source.properties", "w").write("Pkg.BuildId=2")   # an update: the old snapshot would not load
                says[0] = "Not saving state: current state does not support snapshotting"
                self.assertRaisesRegex(mobile.Failed, "saved no snapshot", mobile.prepared, d, "", None)
                says[0] = "Saving snapshot 'default_boot' took 9 ms"
                two = mobile.prepared(d, "", None)
                self.assertEqual((made, False), ([one, two, two], one == two))
                self.assertEqual(sorted(["Agent_Lite.avd", "Agent_Lite.ini", f"{two}.avd", f"{two}.ini"]), sorted(os.listdir(f"{t}/avd")))

    def test_what_an_emulator_writes_goes_when_it_is_killed_or_its_port_is_taken_again(self):   # 68 GB of killed phones' disks filled C:
        with tempfile.TemporaryDirectory() as t:
            d = f"{t}/run"; os.makedirs(d); os.makedirs(f"{t}/sdk/emulator")
            exe = f"{t}/sdk/emulator/emulator.exe"
            open(exe, "w").write('#!/bin/sh\n[ "$TMP" = "$TEMP" ] && case $WSLENV in *TMP/p:TEMP/p*) echo disk > "$TMP/$$.qcow2";; esac\n')
            os.chmod(exe, 0o755)
            killed, there = [], lambda: sorted(os.listdir(f"{t}/temp"))
            real = mobile.subprocess.Popen

            def ended(*a, **k):   # what it writes is there once it answers on its port
                p = real(*a, **{**k, "cwd": t})
                p.wait()
                return SimpleNamespace(poll=lambda: None, pid=p.pid)
            with mock.patch.multiple(mobile, SDK=f"{t}/sdk", TEMPS=f"{t}/temp", listening=lambda: set(), holder=lambda port: "77", until=lambda *a: None, kill=lambda pid, image: killed.append(pid)), \
                    mock.patch.object(mobile.subprocess, "Popen", ended), mock.patch.object(mobile, "directory", return_value=d), mock.patch.object(mobile, "ONE_PHONE", f"{t}/lock"), \
                    open(f"{t}/lock", "w") as lock:
                mobile.emulator(d, "", "phone", lock)
                first = os.listdir(f"{t}/temp/5560")
                self.assertEqual(1, len(first))
                mobile.emulator(d, "", "phone", lock)   # the one before died and no one stopped it
                self.assertEqual((1, False), (len(os.listdir(f"{t}/temp/5560")), first == os.listdir(f"{t}/temp/5560")))
                mobile.stop("x")
                self.assertEqual(([], True), (there(), "77" in killed))

    @contextlib.contextmanager
    def one_phone(self):
        """An emulator that runs until its launcher is killed; each `start` boots the phone of a directory, as mobile.boot does."""
        with tempfile.TemporaryDirectory() as t:
            os.makedirs(f"{t}/sdk/emulator")
            open(exe := f"{t}/sdk/emulator/emulator.exe", "w").write("#!/bin/sh\nexec sleep 600\n")
            os.chmod(exe, 0o755)
            real, ended = subprocess.Popen, []

            def launcher(d):
                return int(open(f"{d}/launcher").read().split()[0])

            def start(who):
                os.makedirs(d := f"{t}/live/mobile-{who}", exist_ok=True)
                with mobile.memory.starting("phone", "live", who), mobile.alone(d) as lock:   # as mobile.start does
                    mobile.emulator(d, "", "phone", lock)
                return d
            with mock.patch.multiple(mobile, SDK=f"{t}/sdk", TEMPS=f"{t}/temp", ONE_PHONE=f"{t}/lock", listening=lambda: set(), holder=lambda port: "77", until=lambda *a: None,
                                     kill=lambda pid, image: ended.append(pid)), \
                    mock.patch.object(mobile.subprocess, "Popen", lambda *a, **k: real(*a, **{**k, "cwd": t})), \
                    mock.patch.object(mobile.memory, "free", lambda: 50), mock.patch.object(mobile.room, "building", lambda: False), mock.patch.dict(os.environ, HD_SLOTS=t, HD_PLACE="P2 1 1 1"), \
                    contextlib.redirect_stderr(io.StringIO()) as said:
                try:
                    yield SimpleNamespace(start=start, launcher=launcher, ended=ended, said=said, t=t)
                finally:
                    for f in glob.glob(f"{t}/live/*/launcher"):
                        with contextlib.suppress(ProcessLookupError):
                            os.kill(int(open(f).read().split()[0]), 9)

    def test_a_phone_starts_once_the_one_before_it_has_ended(self):
        with self.one_phone() as one:
            first, second = one.start("a"), []   # its start is over: what holds the lock now is the phone
            waits = threading.Thread(target=lambda: second.append(one.start("b")))
            waits.start()
            while "waits for the phone of live as a to end" not in one.said.getvalue():
                self.assertTrue(waits.is_alive())
                time.sleep(0.05)
            self.assertFalse(os.path.exists(f"{one.t}/live/mobile-b/launcher"))
            self.assertEqual([], one.ended)
            os.kill(one.launcher(first), 9)   # killed, not stopped
            waits.join()
            self.assertEqual([f"{one.t}/live/mobile-b"], second)
            self.assertIn("77", one.ended)   # what Windows left of the first

    def test_a_server_brought_up_again_keeps_what_stops_its_phone(self):
        with tempfile.TemporaryDirectory() as t:
            for d in "token", "mobile", "mobile-b":
                os.makedirs(f"{t}/{d}")
                open(f"{t}/{d}/serial", "w").close()
            open(f"{t}/client.key", "w").close()
            server.cleared(t)
            self.assertEqual(["mobile/serial", "mobile-b/serial"], sorted((os.path.relpath(f, t) for f in glob.glob(f"{t}/**", recursive=True) if os.path.isfile(f)), key=len))

    def test_a_check_does_not_wait_for_the_phone_its_own_run_left_up(self):
        with self.one_phone() as one:
            one.start("client-x")
            self.assertRaisesRegex(mobile.Failed, "stop live as client-x, then again", one.start, "check-client-x")

    def test_a_killed_start_leaves_a_phone_that_stop_still_ends(self):   # the emulator boots, on no port yet
        with self.one_phone() as one:
            d = one.start("a")
            os.remove(f"{d}/emulator.pid")
            with mock.patch.object(mobile, "holder", side_effect=["", "77", "77"]):
                mobile.end(d)
            self.assertIn("77", one.ended)

    def test_a_mobile_with_any_way_out_but_the_allowed_one_is_refused(self):
        def phone(resolves="", opens="", silent=""):
            def adb(_, command):
                if "hello-$h" in command:
                    return "".join(f"{h}  16\n" for h in mobile.ALLOWED if h != silent)
                if "$h 443 </dev/null" in command:
                    return "".join(f"nc: {h}:443: No address associated with hostname\n" for h in mobile.BLOCKED if h != resolves)
                return (f"open {opens}\n" if opens else "") + "done\n" if "nc -w 5" in command else ""
            return mobile.reachable(adb)
        self.assertEqual("", phone())
        self.assertEqual("auth.jagex.com resolves", phone(resolves="auth.jagex.com"))
        self.assertEqual("8.8.8.8", phone(opens="8.8.8.8"))
        self.assertEqual("static.runelite.net does not answer", phone(silent="static.runelite.net"))
        self.assertIn("were not tried", mobile.reachable(lambda *a: ""))   # adb that answers nothing proves nothing

    def replayed(self, *passes, premise=False, transcripts=(), kept_at="", edited="", more=None, logins=None, live="", gives=False, refused="", checked=()):
        """A replay of a, b and c, of which b and c have an official recording. passes: what verify.py exits with for each change played in each pass.
        kept_at: land.py's HD_PASSED; edited: the change whose scenario is another one now;
        more: {change: a criterion it has besides}; logins: {change: the recordings its play leaves}; live: the change that landed before; gives: after its first scenario it gives way to another;
        refused: what the replay before refused; checked: the trees checked for the same change, in order."""
        changes = {s: SimpleNamespace(criteria=[*([more[s]] if s in (more or {}) else []), {"id": s, "steps": [{"tool": "x"} if s == edited else {}], **({"recorded": {"Talk-to": [1]}} if s != "a" else {})}]) for s in "abc"}
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.modes, there = [], set()
        logins = {"b": ["b"], "c": ["c"]} if logins is None else logins
        name, played, seen, said, kept = os.path.basename(os.getcwd()), [], [], io.StringIO(), os.path.join(t.name, f"{os.path.basename(os.getcwd())}.failed")
        with open(kept, "w") as f:
            f.write("of the replay before\n" + "".join(f"first pass: FAIL verify/{s}@desktop {s}: x -> s\n" for s in refused))
        with open(os.path.join(t.name, "steps.jsonl"), "w") as f:
            f.writelines(json.dumps({"name": of, "repo": "ok", "tree": tree, "step": "check"}) + "\n" for of, tree in [*((name, x) for x in checked), ("check-another", "others")])

        def look():
            file = open(kept).read() if os.path.exists(kept) else ""
            self.assertEqual(file, "".join(x for x in said.getvalue().splitlines(True) if x.startswith("first pass: ")))
            return file.count("FAIL")

        def up(_, __, quests, **___):
            self.modes.append(quests)
            there.clear()   # its desktops are new, and so are their recordings
            os.makedirs(os.path.join(t.name, name), exist_ok=True)
            server.cleared(os.path.join(t.name, name))
            played.append([])
            seen.append(look())

        def verify_run(argv, env, **_):
            slug, id, _ = replay.verify.asked(argv[2])
            self.assertEqual(self.modes[-1], next(x for x in changes[slug].criteria if x["id"] == id).get("quests", "respect-progress"))
            there.update((logins or {}).get(slug, ()))
            seen.append(look())
            played[-1].append(slug)
            code = passes[len(played) - 1].get(slug, 0)
            return subprocess.CompletedProcess([], code, f"FAIL verify/{slug}@desktop {slug}: x -> s\n" if code == 1 else f"ok {slug}\n")
        with mock.patch.multiple(replay.server, built=mock.DEFAULT, up=up, down=mock.DEFAULT, STATE=t.name) as on, \
                mock.patch.object(replay.desktop, "stop"), mock.patch.object(replay.mobile, "stop"), mock.patch.object(replay, "client", return_value={}) as clients, \
                mock.patch.object(replay.desktop, "unanswered", return_value="/kept") as unanswered, mock.patch.object(replay.desktop, "transcripts", side_effect=[(t if isinstance(t, dict) else dict(enumerate(t)), {}) for t in transcripts]), \
                mock.patch.object(replay.desktop, "recordings", lambda _: set(there)), mock.patch.object(replay.store, "STATE", t.name), \
                mock.patch.object(replay.ab, "recordings", return_value=[]), mock.patch.object(replay.ab, "compare", return_value=([], "Talk-to")), \
                PROMISED(shorter=mock.Mock(side_effect=itertools.chain(["another"] * gives, itertools.repeat(""))), called=lambda *_: "another", of=lambda f: ()), \
                mock.patch.object(replay.facts, "config"), mock.patch.object(replay.facts, "changes", return_value=changes), \
                mock.patch.object(replay.facts, "landing", lambda _, c: "live" if c is changes.get(live) else ""), \
                mock.patch.object(replay.subprocess, "run", side_effect=verify_run), \
                mock.patch.dict(os.environ, HD_LIVE="l", HD_RECORDINGS="/r" if transcripts else "", HD_PREMISE="1" if premise else "", HD_PASSED=kept_at), \
                contextlib.redirect_stdout(said):
            code = replay.main(["a", "b", "c"])
            self.decoded = [x.kwargs["only"] for x in replay.desktop.transcripts.call_args_list]
        self.assertEqual(len(played) + bool(played), on["down"].call_count)   # first what a dead replay of its name left
        self.assertEqual([mock.call(name, mock.ANY, {}, "its promise", mock.ANY)] * sum(map(len, played)), clients.call_args_list)
        self.assertEqual(75 in passes[0].values(), unanswered.called)   # before the clients are gone
        refused = [x.split()[1] for x in said.getvalue().splitlines() if x.startswith("FAIL ")]   # what land.py reads as the change's
        return code, ["".join(p) for p in played], seen, refused, said.getvalue()

    def test_a_scenario_refuses_only_when_it_fails_twice_and_only_what_failed_is_played_again(self):
        self.assertEqual((0, ["abc"], [0, 0, 0, 0], []), self.replayed({})[:4])
        # each failure is said, and in the file, before the next change is played and through the second pass's new server
        self.assertEqual((1, ["abc", "ac"], [0, 0, 1, 1, 2, 2, 2], ["verify/c@desktop"]), self.replayed({"a": 1, "c": 1}, {"c": 1})[:4])
        code, played, _, refused, said = self.replayed({"b": 1}, {})
        self.assertEqual((75, ["abc", "b"], []), (code, played, refused))
        self.assertIn("unsteady", said)
        code, played, _, refused, said = self.replayed({"a": 1, "b": 75})   # a client that did not answer ends it
        self.assertEqual((75, ["ab"]), (code, played))
        self.assertIn("kept: /kept", said)
        self.assertEqual((1, ["abc"], ["verify/b@desktop"]), (lambda r: (r[0], r[1], r[3]))(self.replayed({"b": 1}, premise=True)))
        self.assertEqual((1, ["aabc"]), self.replayed({"b": 1}, premise=True, more={s: {"id": "more", "steps": [{}]} for s in "ab"})[:2])   # to a change's first refusal

    def test_a_comparison_that_fails_is_played_again_for_the_changes_compared(self):
        code, played, _, refused, _ = self.replayed({}, {}, transcripts=([], []))
        self.assertEqual((1, ["abc", "bc"], ["verify/recording@recording"] * 2), (code, played, refused))
        code, played, _, refused, said = self.replayed({}, {}, transcripts=([], ["ours"]))
        self.assertEqual((75, ["abc", "bc"], []), (code, played, refused))
        self.assertEqual(2, said.count("first pass: FAIL verify/recording@recording"))

    def test_a_scenario_of_the_other_quest_mode_is_played_on_a_server_of_it(self):
        one = {"id": "assumed", "quests": "assume-completed", "steps": [{}]}
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual((0, ["abc", "b"]), self.replayed({}, {}, more={"b": one}, kept_at=f"{t}/tree--")[:2])
            self.assertEqual(["respect-progress", "assume-completed"], self.modes)
            self.assertEqual(3, len(os.listdir(t)))
            self.assertEqual((1, ["abc", "b", "b", "b"], ["verify/b@desktop"]), (lambda r: (r[0], r[1], r[3]))(self.replayed({}, {"b": 1}, {}, {"b": 1}, more={"b": one}, kept_at=f"{t}/other--")))
            self.assertEqual(5, len(os.listdir(t)))   # b passed in one mode alone
        self.assertEqual((0, ["abc"]), self.replayed({})[:2])
        self.assertEqual(["respect-progress"], self.modes)
        played = []
        with mock.patch.object(verify.facts, "config", return_value=SimpleNamespace(clients={"desktop": []})), mock.patch.object(verify.facts, "changes", return_value={"x": SimpleNamespace(criteria=[{"id": "a", "source": "s", "steps": [{}]}, {"source": "s", **one}])}), \
                mock.patch.object(verify, "Client", lambda *_: SimpleNamespace(tools=(), unread=lambda *_: "", close=lambda: None)), mock.patch.object(verify, "replay", lambda *_: played.append(1) or ""):
            for one in ("assumed", "a"):
                with contextlib.redirect_stdout(io.StringIO()) as said:
                    self.assertEqual(0, verify.main([f"x/{one}"]))
                self.assertEqual(f"ok x {one}@desktop\n", said.getvalue())
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(75, verify.main(["x/gone"]))   # edited away since it was asked for: no pass

    def test_a_loot_tracker_script_sent_before_the_inventory_of_its_tick_refuses_its_change(self):   # the client's own history shows either order alike
        script, inv = "    [runclientscript] id=7197, types=[int], values=[57]\n", "    [update_inv_partial] com=-1:64209, id=inv (93)\n"
        other = "    [update_inv_partial] com=-1:1, id=bank (95)\n"
        good, bad = f"[1]\n{inv}{script}{other}\n[2]\n{inv}", f"[1]\n{script}{inv}"
        self.assertEqual(("", "script 7197 is sent before the inventory of its tick"), (replay.ab.early(good), replay.ab.early(bad)))
        loot = {"id": "tracked", "steps": [{"tool": "get_script_history", "arguments": {"scriptId": 7197}, "expect": {"total": 1}}]}
        play = lambda texts: self.replayed({}, {}, more={"a": loot, "b": loot}, logins={"a": ["1"], "b": ["2", "3"]}, transcripts=(texts, texts))
        code, played, _, refused, _ = play({"0": bad, "1": good, "2": good, "3": bad})
        self.assertEqual((1, ["aabbc", "bb"], ["verify/loot-order@recording"]), (code, played, refused))
        self.assertEqual(1, play({"2": good, "3": good})[0])   # a left none that decodes

    def test_what_our_server_says_is_held_to_what_the_recordings_have_of_the_same_words(self):
        npc = lambda text, expression=588, id=7, name="Bob": ("    [if_opensub] com=chatbox:chatmodal (162:567), id=chat_left (231), type=modal\n"
                                                 f"    [if_setnpchead] com=chat_left:head (231:2), id=bob ({id})\n    [if_setanim] com=chat_left:head (231:2), id=x ({expression})\n"
                                                 f'    [if_settext] com=chat_left:name (231:4), text="{name}"\n    [if_settext] com=chat_left:text (231:6), text="{text}"\n    [server_tick_end] \n')
        item = lambda zoom, id=4: f'    [if_opensub] com=162:567, id=193, type=modal\n    [if_setobject] com=193:1, id={id}, zoomorcount={zoom}\n    [if_settext] com=193:2, text="You flash a handful of pearls."\n    [server_tick_end] \n'
        mine = lambda text, expression=588: (f'    [if_opensub] com=162:567, id=chat_right (217), type=modal\n    [if_setanim] com=217:2, id={expression}\n    [if_settext] com=217:4, text="Zed"\n'
                                            f'    [if_settext] com=217:6, text="{text}"\n    [server_tick_end] \n')
        closed = "    [if_closesub] com=162:567, id=chat_right (217)\n    [server_tick_end] \n"
        menu = lambda text, name="Bob": npc("Hello.", name=name) + f'    [if_opensub] com=162:567, id=219, type=modal\n    [runclientscript] id=58, args=["Select an option", "{text}"]\n    [server_tick_end] \n'
        said = lambda text, type="spam", more="": f'    [message_game] type={type}, message="{text}"\n{more}    [server_tick_end] \n'
        moves = lambda *more: "    [player_info] \n        [idle] player=(index=5, name=Zed, coord=(1, 1, 0))\n" + "".join(f"            [{k}] id={n}\n" for k, n in more) + "    [server_tick_end] \n"
        sound, me = "    [synth_sound] id=9, loops=1, delay=0\n", "local player index: 5\n"
        with tempfile.TemporaryDirectory() as t:
            for n in range(1, 4):
                with open(f"{t}/{n}.txt", "w") as f:
                    f.write(me + npc("I have 1,300 of them<br>here, my friend.") + mine("Well, good luck with that.") + closed + mine("Can you teach me to fish?") + npc("No.") + closed + npc("Well, good luck with that!", name="Skippy") + closed + item(400) + menu("Yes, please.|No, thank you.") + said("You begin setting up the trap.", more=sound) * 2 + moves(("sequence", 30), ("spotanim", 40)) * 2)
            with open(f"{t}/1.log.txt", "w") as f:
                f.write(npc("i have 5 of them here my friend"))
            theirs = ab.official(t)
            unlike = lambda text: ab.unlike(me + text, theirs)[0]
            for refused, why in ((npc("I have 2,500 of them here,<br>my friend."), "is written"), (npc("I have 2500 of them<br>here, my friend."), "is written"), (npc("i have 5 of them<br>here, my friend."), "is written"),
                                 (npc("I have 5 of them<br>here, my friend.", 567), "expression 567, the official game's is said with expression 588 (rsprox 1)"), (said("I have 5 of them<br>here, my friend."), "is a message of the chat, the official game's is a line of an npc"),
                                 (menu("Yes please.|No thank you."), "is written"), (item(300), "has the zoom 300"), (said("You begin setting up the trap.", "gamemessage", sound), "is of type gamemessage"), (said("You begin setting up the trap."), "comes without sound 9"), (moves(("sequence", 30)), "comes without spotanim 40"),
                                 # what is said in a talk is held to the talks with the same npc, whichever of its forms it has: the side, the writing, the expression
                                 (npc("Well, good luck with that."), "is a line of an npc, the official game's is a line of the player"), (npc("No.") + mine("Well good luck with that."), "is written"), (npc("No.") + mine("Well, good luck with that.", 567), "is said with expression 567"),
                                 (npc("No.", name="Skippy") + mine("Well, good luck with that!"), "is a line of the player, the official game's is a line of an npc"), (npc("Well, good luck with that.", id=9, name="Skippy"), "is written"),
                                 (mine("Can you teach me to fish.") + npc("No."), "is written"), (npc("No.", name="Cook") + closed + mine("Can you teach me to fish.") + npc("No."), "is written")):
                self.assertEqual(1, len(unlike(refused)), unlike(refused))
                self.assertIn(why, unlike(refused)[0])
            for allowed in (npc("I have 5 of them<br>here, my friend."), npc("I have 5 of them<br>here, my friend.", 567, name="Ann"), npc("No.", name="Cook") + mine("Well, good luck with that!"), npc("Words no recording has<br>of anyone at all."), menu("Yes, please.|No, thank you."), menu("Yes please.|No thank you.", "Ann"), item(400), item(300, 5),
                            said("You begin setting up the trap.", more=sound), said("Of them here."), moves(("sequence", 31))):
                self.assertEqual([], unlike(allowed), allowed)
            for text, told, held in ((npc("No.") + mine("Well, good luck with that."), 1, 1), (npc("No.", name="Cook") + mine("Well, good luck with that."), 1, 0), (npc("Words no recording has<br>of anyone at all."), 1, 0), (npc("No."), 0, 0)):
                self.assertEqual((told, held), tuple(map(len, ab.unlike(me + text, theirs)[1:])), text)   # not held is no pass: the replay says how many were
            text = {"1": me + item(300) + npc("No.", name="Cook") + mine("Well, good luck with that.")}
            play = lambda **more: self.replayed({}, {}, logins={"a": ["1"]}, transcripts=(text, text), **more)
            with mock.patch.object(ab, "official", return_value=theirs):
                code, played, _, refused, _ = play()
                self.assertEqual((1, ["abc", "a"], ["verify/form@recording"]), (code, played, refused))
                code, played, _, refused, _ = self.replayed({}, {}, {}, logins={"a": ["1"]}, transcripts=(text, {}, text), gives=True)   # its desktop is gone before the rest is played
                self.assertEqual((1, ["a", "bc", "a"], ["verify/form@recording"]), (code, played, refused))
                code, played, _, refused, said_ = play(live="a")   # no landing is the fix of what was live before it
            self.assertEqual((0, ["abc"], []), (code, played, refused))
            self.assertIn("live already, unlike the recordings: a: ", said_)
            self.assertIn("a: of 2 texts of 5 words or more told in 1 logins, 1 held to a recording that has them, the others to none", said_)

    def test_the_order_is_read_in_every_login_of_a_play_however_few_were_written_by_its_end(self):
        """RSProx's files as a play leaves them: a login is <name>.bin.part alone until its logout writes <name>.bin, a while after the login screen."""
        script, inv = "    [runclientscript] id=7197, types=[int], values=[57]\n", "    [update_inv_partial] com=-1:64209, id=inv (93)\n"
        good, early = f"[1]\n{inv}{script}", f"[1]\n{script}{inv}"
        change = SimpleNamespace(criteria=[{"id": "t", "on": ["admin"], "steps": [{"tool": "get_script_history", "arguments": {"scriptId": 7197}, "expect": {"total": 1}}]}])

        def play(*texts, ended=False, broken="", unseen=False, unwritten=False):
            """What the replay says of a play whose logins got `texts`, each but the last ended by a relog. ended: its desktop's JVMs are gone at the logout; broken: the decoder's last words; unwritten: RSProx gave the name up without a write."""
            with tempfile.TemporaryDirectory() as t:
                folder, late, open_ = f"{t}/desk/run/1/home/.rsprox/binary/openrune-qa", [], []
                os.makedirs(folder)
                os.makedirs(f"{t}/desk/jdk/bin")
                os.makedirs(f"{t}/state/{os.path.basename(os.getcwd())}")
                with open(f"{t}/desk/run/1/owner", "w") as f:
                    f.write(f"v10:{os.path.basename(os.getcwd())} 0 0 ")

                def write(name, text):
                    with open(f"{folder}/{name}", "w") as f:
                        f.write(text)

                def login(text):
                    if open_:   # RSProx gives up the name of the login before
                        os.remove(f"{folder}/{open_[-1][0]}.bin.part")
                    open_.append((f"login{len(open_)}", text))
                    write(f"{open_[-1][0]}.bin.part", "")

                def verify_run(argv, **_):
                    for text in () if unseen else texts:
                        if open_:
                            write(f"{open_[-1][0]}.bin", open_[-1][1])
                        login(text)
                    return subprocess.CompletedProcess(argv, 0, "ok a\n")

                def slept(_):
                    if unwritten:
                        os.remove(f"{folder}/{open_[-1][0]}.bin.part")
                    elif late:
                        write(*late.pop())

                def windows(*a, **_):
                    return f"recording 0 at\n{broken}" if broken else transcriber(a[-1])

                def logout(*_):
                    if open_ and not ended:
                        late.append((f"{open_[-1][0]}.bin", open_[-1][1]))
                with mock.patch.multiple(replay.server, built=mock.DEFAULT, up=mock.DEFAULT, down=mock.DEFAULT, STATE=f"{t}/state"), mock.patch.object(replay.desktop, "stop"), mock.patch.object(replay.mobile, "stop"), \
                        mock.patch.object(replay, "client", return_value={"HD_ADMIN": '{"port": "7780-k"}'}), PROMISED(), mock.patch.object(replay.facts, "config"), \
                        mock.patch.object(replay.facts, "changes", return_value={"a": change}), mock.patch.object(replay.subprocess, "run", side_effect=verify_run), \
                        mock.patch.multiple(replay.desktop, DESK=f"{t}/desk", win=lambda p: p, windows=windows, compiled=lambda: ("", ""), marked=lambda n: [] if ended else ["1"]), \
                        mock.patch.object(replay.desktop.desktop_login, "act", side_effect=logout), mock.patch.object(replay.desktop.time, "sleep", slept), \
                        mock.patch.dict(os.environ, HD_LIVE="l", HD_RECORDINGS="", HD_PREMISE="1", HD_PASSED=""), contextlib.redirect_stdout(io.StringIO()) as said:
                    code = replay.main(["a"])
                return code, said.getvalue()
        ok, refused = (0, "ok a\nok a loot-order@recording\n"), "script 7197 is sent before the inventory of its tick"
        self.assertEqual(ok, play(good))
        self.assertEqual(ok, play(good, good))
        for texts in (early,), (early, good), (good, early):
            code, said = play(*texts)
            self.assertEqual(1, code)
            self.assertIn(refused, said)
        for why, how in {"no login of a desktop was seen in its play": {"unseen": True}, "RSProx never wrote login0.bin": {"unwritten": True},
                         "RSProx does not decode login0.bin: java.exe ended: recording 0 at out of memory": {"broken": "out of\nmemory"}}.items():
            code, said = play(good, **how)
            self.assertEqual(1, code)
            self.assertIn(f"FAIL verify/loot-order@recording a: {why} -> ", said)
        self.assertEqual((75, "desktop 1 ended before RSProx wrote its recording\n"), play(good, good, ended=True))   # the host's, though the login before it was written

    def test_a_desktop_s_recordings_are_decoded_in_one_jvm_and_one_that_is_not_leaves_the_others_theirs(self):
        with tempfile.TemporaryDirectory() as t:
            os.makedirs(folder := f"{t}/run/1/home/.rsprox/binary/openrune-qa")
            with open(f"{t}/run/1/owner", "w") as f:
                f.write("v10:s 0 0 ")
            all_ = {f"{folder}/{x}.bin": x for x in "abcd"}
            for b, x in all_.items():
                with open(b, "w") as f:
                    f.write(x)
            jvms, bad_ = [], {}

            def windows(*a, ok, **_):
                jvms.append(said := transcriber(a[-1], **bad_))
                if not ok(1 if not said else 0):
                    raise desktop.Failed("java.exe: no memory")
                return said

            def got(**bad):
                jvms.clear()
                bad_.clear()
                bad_.update(bad)
                texts, why = desktop.transcripts("s", only=only)
                return "".join(texts.values()), {os.path.basename(b): x for b, x in why.items()}, len(jvms)
            with mock.patch.multiple(desktop, DESK=t, win=lambda p: p, windows=windows, compiled=lambda: ("", "")):
                only = None
                self.assertEqual(("abcd", {}, 1), got())
                self.assertEqual(("acd", {"b.bin": "RSProx does not decode b.bin: too short"}, 1), got(refused="b"))
                self.assertEqual(("acd", {"b.bin": "RSProx does not decode b.bin: java.exe ended: recording 0 at recording 0 decoded recording 1 at"}, 2), got(ends="b"))
                self.assertEqual("abc", got(ends="d")[0])
                with self.assertRaisesRegex(desktop.Failed, "no memory"):   # the host's: no recording is to blame
                    got(none=True)
                only = {f"{folder}/{x}.bin" for x in "bd"}
                self.assertEqual(("bd", {}, 1), got())
                only = {"another desktop's"}
                self.assertEqual(("", {}, 0), got())

    def test_a_replay_has_only_the_logins_of_what_passed_decoded(self):
        self.replayed({"b": 1}, {}, logins={"a": ["1"], "b": ["2"], "c": ["3", "4"]}, transcripts=(["ours"], ["ours"]))
        self.assertEqual([{"1", "3", "4"}, {"2"}], self.decoded)
        self.replayed({"a": 1, "b": 1, "c": 1}, {}, logins={"a": ["1"], "b": ["2"], "c": ["3"]}, transcripts=([],))
        self.assertEqual([{"1", "2", "3"}], self.decoded)   # the first pass has none to compare

    def test_a_replay_plays_only_what_has_not_passed_on_its_tree(self):
        def tree():
            t = tempfile.TemporaryDirectory()
            self.addCleanup(t.cleanup)
            return f"{t.name}/ok/tree--"
        at = tree()
        self.assertEqual((75, ["abc", "b"]), self.replayed({"b": 1}, {}, kept_at=at)[:2])
        self.assertEqual((75, ["b", "b"]), self.replayed({"b": 1}, {}, kept_at=at)[:2])   # unsteady is no pass, however often
        self.assertEqual((1, ["b", "b"]), self.replayed({"b": 1}, {"b": 1}, kept_at=at)[:2])
        self.assertEqual((0, ["b"]), self.replayed({}, kept_at=at)[:2])
        self.assertEqual((0, []), self.replayed({}, kept_at=at)[:2])
        self.assertEqual((0, ["c"]), self.replayed({}, kept_at=at, edited="c")[:2])
        self.assertEqual((0, ["abc"]), self.replayed({}, kept_at=tree())[:2])
        at = tree()
        self.assertEqual((75, ["ab"]), self.replayed({"b": 75}, kept_at=at)[:2])   # stopped there: what passed before it is kept
        self.assertEqual((0, ["bc"]), self.replayed({}, kept_at=at)[:2])

    def test_a_replay_plays_first_what_the_last_tree_refused_then_what_it_never_reached(self):   # a merge's first fault came after 91 passes and four hours, and its mend's tree would have begun with the 91
        with tempfile.TemporaryDirectory() as t:
            def on(tree, *passes, **k):
                return self.replayed(*passes, kept_at=f"{t}/ok/{tree}-", **k)[:2]
            self.assertEqual((75, ["abc"]), on("one", {"b": 1, "c": 75}))   # a passed, b is refused, c has no answer yet
            quests = {"b": {"id": "b2", "quests": "assume-completed", "steps": [{}]}}
            self.assertEqual((0, ["b", "b", "c", "a"]), on("two", {}, {}, {}, {}, refused="b", checked=["one"], more=quests))   # its other quest mode too, and all are played
            self.assertEqual((0, ["abc"]), on("three", {}))   # nothing is known: another change's trees say nothing
            self.assertEqual((0, ["abc"]), on("four", {}, checked=["one", "three"]))   # all of them passed on the last
            self.assertEqual((0, ["bc", "a"]), on("five", {}, {}, checked=["one", "five"]))   # no refusal is left: neither passed; this tree itself is none before it
            self.assertEqual((0, ["b", "ac"]), on("six", {}, {}, checked=["four"], edited="b"))   # an edited scenario passed nowhere
            self.assertEqual((75, ["ab"]), on("seven", {"b": 75}))
            self.assertEqual((0, ["bc", "a"]), on("eight", {}, {}, checked=["four", "seven"]))   # what only an older tree passed comes before what the last did
            self.assertEqual((1, ["b", "ac", "b"]), on("nine", {"b": 1}, {}, {"b": 1}, refused="b", checked=["four"]))   # it is refused as ever: when it fails again, after the rest

    def test_what_the_last_replay_refused_is_read_of_the_check_and_of_the_landing(self):
        with tempfile.TemporaryDirectory() as t, mock.patch.object(replay.server, "STATE", t), mock.patch.object(replay.store, "STATE", t):
            for name, slug in (("land-x", "a"), ("check-x", "b"), ("check-y", "c")):
                with open(f"{t}/{name}.failed", "w") as f:
                    f.write(f"first pass: FAIL verify/form@recording {slug}: says b: no -> as a recording has it\n")
            self.assertEqual({"a": 0, "b": 0, "c": 1}, replay.turns("check-x", f"{t}/ok/tree-", {s: f"{t}/ok/tree-{s}-0" for s in "abc"}))

    def test_a_change_with_recordings_is_kept_only_once_it_was_compared(self):
        with tempfile.TemporaryDirectory() as t:
            at = f"{t}/tree--"
            self.assertEqual((75, ["abc"]), self.replayed({"c": 75}, transcripts=(["ours"],), kept_at=at, live="a")[:2])   # b passed its scenario, and was not compared
            code, played, _, _, said = self.replayed({"c": 1}, {}, transcripts=(["ours"], ["ours"]), kept_at=at, live="a")
            self.assertEqual((75, ["bc", "c"]), (code, played))   # b is compared though c failed
            self.assertEqual((1, ["c", "c"]), self.replayed({}, {}, transcripts=([], []), kept_at=at, live="a")[:2])   # a refused comparison is no pass
            self.assertEqual((0, ["c"]), self.replayed({}, transcripts=(["ours"],), kept_at=at, live="a")[:2])

    def test_a_desktop_that_does_not_answer_leaves_what_tells_why(self):
        """Each of its JVMs' stacks, its logs and the host's facts; a program that does not answer either says so in its file."""
        with tempfile.TemporaryDirectory() as t:
            os.makedirs(f"{t}/desk/run/3/home/.runelite/logs")
            for f, text in {"owner": "v10:x 1 1", "launch.log": "launched", "home/.runelite/logs/client.log": "drew"}.items():
                with open(f"{t}/desk/run/3/{f}", "w") as to:
                    to.write(text)

            def ran(a, **_):
                if a[0].endswith("powershell.exe"):
                    raise subprocess.TimeoutExpired(a, 1)
                return subprocess.CompletedProcess(a, 0, "7 RuneLite -Dosrstest.marker=osrs-test-run3\n8 RuneLite -Dosrstest.marker=osrs-test-run31\n" if a[0].endswith("jps.exe") else " ".join(a), "")
            with mock.patch.object(desktop, "DESK", f"{t}/desk"), mock.patch.object(desktop.store, "STATE", t), mock.patch.object(desktop.subprocess, "run", ran):
                top = desktop.unanswered("x", "no client: step 2")
            kept = {}
            for f in os.listdir(top):
                with open(f"{top}/{f}") as of:
                    kept[f] = of.read()
        self.assertEqual({"why", "sockets", "windows-memory", "windows-sockets", "jvms", "3-RuneLite-stacks", "3-launch.log", "3-client.log", "processes", "kernel"}, set(kept))
        self.assertEqual("no client: step 2\n", kept["why"])
        self.assertIn("--pid 7", kept["3-RuneLite-stacks"])
        self.assertIn("timed out", kept["windows-memory"])

    def test_a_client_that_does_not_answer_is_named_with_its_step(self):
        client = verify.Client.__new__(verify.Client)
        client.ask = mock.Mock(side_effect=[{"content": []}, verify.NoClient("admin: no answer")])
        with self.assertRaises(verify.NoClient) as e:
            verify.replay(client, {"port": "7780-secret"}, [{"tool": "get_status"}, {"tool": "press_key", "arguments": {"key": "Escape"}}])
        self.assertEqual('admin: no answer, asked press_key {"key": "Escape"}, step 2', str(e.exception))

    def test_a_scenario_reads_nothing_the_one_before_it_left(self):   # 35 changes together refused what each alone passed; a wand one scenario wielded refused the next of its change
        """Each client's account holds what was played on it: a scenario passes when it is all it finds there."""
        held, played, on = {}, [], {"a": ["admin", "mobile"], "b": ["admin"], "c": ["desktop"], "d": ["mobile", "mobile_admin"]}
        changes = {s: SimpleNamespace(criteria=[{"id": f"{s}{n}", "on": on[s], "steps": [{}]} for n in ((1, 2) if s == "b" else (1,))]) for s in on}

        def run(argv, env=None, **_):
            script, *words = argv[1:]
            if script.endswith("verify.py"):
                slug, id, c = replay.verify.asked(words[0])
                self.assertIn(f"HD_{c.upper()}", env)
                held[c].append(id)
                played.append(words[0])
                return subprocess.CompletedProcess(argv, int(held[c] != [id]), f"ok {id}\n" if held[c] == [id] else f"FAIL verify/{id}@{c} {slug}: x -> s\n")
            phone, admin = script.endswith("mobile.py"), words[-1] == "admin"
            c = "mobile" + "_admin" * admin if phone else "admin" if admin else "desktop"
            if phone:   # one emulator: it is no longer the player it was
                held.pop("mobile", None), held.pop("mobile_admin", None)
            elif words[0] == "again":
                self.assertEqual("7780-a", words[2])   # the desktop it is, named by its port
            held[c] = []
            played.append((words[0], c))
            return subprocess.CompletedProcess(argv, 0, "serial mobile-1 account h1m" if phone else f"port {'7780-a' if c == 'admin' else '7781-d'} account h1")
        with mock.patch.multiple(replay.server, built=mock.DEFAULT, up=mock.DEFAULT, down=mock.DEFAULT), \
                mock.patch.object(replay.desktop, "stop", lambda name: played.append("no desktop")), \
                mock.patch.object(replay.mobile, "stop", lambda name: played.append("no phone")), \
                PROMISED(), mock.patch.object(replay.facts, "config"), mock.patch.object(replay.facts, "changes", return_value=changes), \
                mock.patch.object(replay.subprocess, "run", side_effect=run), \
                mock.patch.dict(os.environ, HD_LIVE="l"), contextlib.redirect_stdout(io.StringIO()) as said:
            self.assertEqual(0, replay.main(list("abcd")), said.getvalue())
            # the phone's one after another, and it is another run's before the rest is played
            self.assertEqual(["no desktop", "no phone", ("start", "mobile"), "a/a1@mobile", ("again", "mobile"), "d/d1@mobile", ("again", "mobile_admin"), "d/d1@mobile_admin", "no phone",
                              ("start", "admin"), "a/a1@admin", ("again", "admin"), "b/b1@admin", ("again", "admin"), "b/b2@admin", "no desktop", ("start", "desktop"), "c/c1@desktop", "no desktop", "no phone"], played)
            self.assertEqual("ok a1\nok a1\nok b1\nok b2\nok c1\nok d1\nok d1\n", said.getvalue())   # in the order the changes were given
            played.clear(), held.clear()
            self.assertEqual(0, replay.main(["b/b2"]))   # by hand, one of them
            self.assertEqual(["no desktop", "no phone", ("start", "admin"), "b/b2@admin", "no desktop", "no phone"], played)
            self.assertEqual(75, replay.main(["b/b3"]))
            with mock.patch.object(replay.facts, "propose") as propose:
                self.assertEqual(0, replay.main(["b/b2", "--propose", "p.json"]))
                propose.assert_called_once_with(changes["b"], "p.json")

    def test_a_replay_holds_a_server_only_while_its_client_has_its_memory(self):
        """The server is up only within the promise of one client's memory; one that took that memory itself goes, and what it took is asked for too. A second client takes the first one's."""
        changes, did = {"a": SimpleNamespace(criteria=[{"id": "a1", "on": ["desktop", "mobile", "admin"], "steps": [{}]}])}, []
        has = iter([4.0, 2.5, 9.0, 2.5, 9.0, 5.0])   # before and after each server

        @contextlib.contextmanager
        def promised(kind, name, who="", more=0, plays=1, behind=""):
            did.append(("promised", kind, more))
            yield "its promise"
            did.append("over")

        def run(argv, env=None, **_):
            if argv[1].endswith("verify.py"):
                return subprocess.CompletedProcess(argv, 0, "ok a1\n")
            self.assertEqual("its promise", env["HD_PROMISE"])
            did.append(" ".join([os.path.basename(argv[1])[:-3], *argv[4:]]))
            return subprocess.CompletedProcess(argv, 0, "serial mobile-1 account h1m" if "mobile" in argv[1] else "port 7780-a account h1")
        said = lambda what: lambda *_, **__: did.append(what)
        with mock.patch.multiple(replay.server, built=mock.DEFAULT, up=said("server"), down=said("no server")), \
                mock.patch.object(replay.desktop, "stop", said("no desktop")), mock.patch.object(replay.mobile, "stop", said("no phone")), \
                PROMISED(promised=promised, unpromised=lambda *_: next(has), owe=lambda promise, kind: did.append(("owed", kind))), \
                mock.patch.object(replay.facts, "config"), mock.patch.object(replay.facts, "changes", return_value=changes), mock.patch.object(replay.subprocess, "run", side_effect=run), \
                mock.patch.dict(os.environ, HD_LIVE="l"), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(0, replay.main(["a"]))
        gone = ["no desktop", "no phone", "no server", "over"]
        self.assertEqual([*gone[:3], ("promised", "phone", 0), "server", *gone, ("promised", "phone", 1.5), "server", *gone, ("promised", "phone", 2.0), "server", "mobile", ("owed", "desktop"), "no phone", "desktop admin", ("owed", "desktop"), "no desktop", "desktop", *gone], did)
        self.assertIn("the server left Windows 2.5 GB, too little for the phone", err.getvalue())

    def test_a_replay_gives_the_phone_back_between_two_scenarios_and_plays_the_rest_after(self):
        """The replay of a merge kept the machine's one phone for hours. What is left plays on another server, once each, and is kept as if never cut."""
        changes, did = {s: SimpleNamespace(criteria=[{"id": f"{s}{n}", "on": on, "steps": [{}]} for n, on in enumerate(c, 1)]) for s, c in {"a": [["mobile"]] * 2, "b": [["mobile", "desktop"]], "c": [["mobile"]]}.items()}, []
        waits = {3: "check-x", 1: "check-y"}   # who waits for less, by what this has left

        @contextlib.contextmanager
        def promised(kind, name, who="", more=0, plays=1, behind=""):
            did.append((kind, plays))
            yield "its promise"
            did.append("over")

        def run(argv, env=None, **_):
            if argv[1].endswith("verify.py"):
                did.append(argv[2])
                bad = argv[2] == "a/a1@mobile" and did.count(argv[2]) == 1
                return subprocess.CompletedProcess(argv, int(bad), "FAIL verify/a1@mobile a: x -> s\n" if bad else f"ok {argv[2]}\n")
            return subprocess.CompletedProcess(argv, 0, "serial mobile-1 account h1m" if "mobile" in argv[1] else "port 7780-a account h1")
        with tempfile.TemporaryDirectory() as t, mock.patch.multiple(replay.server, built=mock.DEFAULT, up=lambda *_, **__: did.append("server"), down=mock.DEFAULT, STATE=t), \
                mock.patch.object(replay.desktop, "stop"), mock.patch.object(replay.mobile, "stop"), PROMISED(promised=promised, shorter=lambda name, left, *_: waits.pop(left, ""), called=lambda *_: "the phone of check-x", of=lambda f: ()), \
                mock.patch.object(replay.facts, "config"), mock.patch.object(replay.facts, "changes", return_value=changes), mock.patch.object(replay.subprocess, "run", side_effect=run), \
                mock.patch.dict(os.environ, HD_LIVE="l", HD_PASSED=f"{t}/ok/tree--"), contextlib.redirect_stdout(io.StringIO()) as said, contextlib.redirect_stderr(io.StringIO()) as err:
            code = replay.main(["a", "b", "c"])
            kept = sorted(f[6] for f in os.listdir(f"{t}/ok"))
        self.assertEqual([("phone", 4), "server", "a/a1@mobile", "over", ("phone", 3), "server", "a/a2@mobile", "b/b1@mobile", "over", ("phone", 1), "server", "c/c1@mobile", "b/b1@desktop", "over",
                          ("phone", 2), "server", "a/a1@mobile", "a/a2@mobile", "over"], did)   # a's refusal outlives the first server, and is played again
        self.assertEqual((75, ["b", "c"]), (code, kept), said.getvalue())
        self.assertIn("the phone and the server go, as the phone of check-x waits for what they hold with fewer scenarios: the 4 left are played after", err.getvalue())

    def test_a_wait_says_only_what_its_condition_reads(self):   # an item that came before the wait is no change: its count is what is waited for
        listed = {"tools": json.load(open(os.path.join(verify.ROOT, "mcp", "devtools-snapshot.json")))["tools"]}
        client = verify.Client.__new__(verify.Client)
        client.ask = lambda method, params: listed

        def unread(**given):
            return client.unread([{"tool": "wait_for", "arguments": {"timeoutMs": 20000, **given}}])
        self.assertEqual("", unread(condition="container", itemId=1931, value=1))
        self.assertEqual("", unread(condition="container", containerId=93, itemId=1931))
        self.assertIn("wait_for container does not read amount", unread(condition="container", itemId=1931, amount=1))
        self.assertIn("wait_for stat does not read value", unread(condition="stat", skill="ATTACK", value=1))

    def test_a_batch_says_only_what_its_steps_read(self):   # the client's run_batch drops the rest and plays on
        listed = json.load(open(os.path.join(verify.ROOT, "mcp", "devtools-snapshot.json")))
        for t in listed["tools"]:   # as the bridge lists them
            t["inputSchema"].setdefault("properties", {})["serial"] = {"type": "string"}
        client = verify.Client.__new__(verify.Client)
        client.ask = lambda method, params: listed

        def unread(tool, **given):
            return client.unread([{"tool": "get_status"}, {"tool": "run_batch", "arguments": {"stopOnError": False, "steps": [{"tool": "get_status"}, {"tool": tool, "arguments": given}]}}])
        self.assertEqual("", unread("wait_for", condition="container", itemId=1931, value=2, timeoutMs=2000))
        self.assertIn("step 2.2: wait_for container does not read amount", unread("wait_for", condition="container", itemId=1931, amount=2))
        self.assertIn("step 2.2: walk_to does not read range", unread("walk_to", x=1, y=2, range=1))
        self.assertIn("step 2.2: walk_to does not read serial", unread("walk_to", x=1, y=2, serial="a"))
        self.assertEqual("step 2.2: walk_to needs y", unread("walk_to", x=1))
        self.assertEqual("step 2.2: the client has no tool fly_to", unread("fly_to"))
        self.assertIn("step 2.2.1: walk_to does not read range", unread("run_batch", steps=[{"tool": "walk_to", "arguments": {"x": 1, "y": 2, "range": 1}}]))

    def test_what_a_change_adds_to_the_client_is_said_at_the_freeze_and_must_be_in_the_client_that_plays_it(self):
        def client(**new):   # live's, or one a change added to
            listed, asked = json.load(open(os.path.join(verify.ROOT, "mcp", "devtools-snapshot.json"))), []
            by = {t["name"]: t["inputSchema"].setdefault("properties", {}) for t in listed["tools"]}
            for tool, argument in new.items():
                by.setdefault(tool, {})[argument] = {"type": "string"}
            by["wait_for"]["condition"]["description"] += ", eclipse" if new else ""
            listed["tools"] += [{"name": "fly_to", "inputSchema": {"properties": by["fly_to"]}}] if "fly_to" in by else []
            c = verify.Client.__new__(verify.Client)
            c.ask = lambda method, params: asked.append(params) or listed
            return c, asked

        def wait(**given):
            return {"tool": "wait_for", "arguments": given}
        steps = [{"tool": "click", "arguments": {"x": 1, "y": 2, "twice": True}}, {"tool": "fly_to", "arguments": {"height": 1}}, wait(condition="var", type="varp", id=1, since="walk"),
                 {"tool": "run_batch", "arguments": {"steps": [wait(condition="eclipse", x=1)]}}]
        want = ["step 1: click does not read twice", "step 2: the client has no tool fly_to", "step 3: wait_for var does not read since", "step 4.1: the client has no wait_for eclipse"]
        adds = []
        self.assertEqual("", client()[0].unread(steps, {}, adds))
        self.assertEqual(want, [a.partition(": say it")[0] for a in adds])
        for n, why in enumerate(want):   # a server change's, or one played on a client without it
            self.assertIn(why.partition(": ")[2], client()[0].unread(steps[n:n + 1]))
        for blind in wait(condition="stat", skill="ATTACK", value=1), wait(condition="dialogue", value=1), {"tool": "get_status", "arguments": {"serial": "a"}}:   # no client reads it
            self.assertIn("does not read", client()[0].unread([blind], {}, adds := []))
            self.assertEqual([], adds)
        self.assertIn("needs y", client()[0].unread([{"tool": "click", "arguments": {"x": 1}}], {}, []))
        built, asked = client(click="twice", fly_to="height", wait_for="since")
        self.assertEqual("", built.unread(steps, {"serial": "mine"}))
        self.assertEqual([{"arguments": {"serial": "mine"}}], asked)   # the one that plays it, whatever else is up

    def test_a_scenario_is_played_on_the_client_asked_for_alone(self):
        change, played = SimpleNamespace(criteria=[{"id": "a", "source": "s", "on": ["mobile", "mobile_admin"], "steps": [{}]}]), []

        class Client:
            tools = ()

            def __init__(self, name, argv):
                self.name = name

            def unread(self, *steps):
                return ""

            def close(self):
                pass
        cfg = SimpleNamespace(clients={"mobile": [], "mobile_admin": []})
        with mock.patch.object(verify.facts, "config", return_value=cfg), mock.patch.object(verify.facts, "changes", return_value={"x": change}), \
                mock.patch.object(verify, "Client", Client), mock.patch.object(verify, "replay", lambda c, where, steps: played.append(c.name) or ""), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(0, verify.main(["x/a@mobile_admin"]))
        self.assertEqual(["mobile_admin"], played)

    def test_account_in_a_scenario_is_the_account_of_the_client_that_plays_it(self):
        said = {"joined": True, "members": [{"name": "{account}"}]}
        steps = [{"tool": "enter_input", "arguments": {"text": "{account}"}},
                 {"tool": "run_batch", "arguments": {"steps": [{"tool": "type_chat", "arguments": {"text": "I am {account}!"}}]}, "expect": {"steps": [{"text": "{account}"}]}},
                 {"tool": "get_fc", "expect": said}]
        change, on = SimpleNamespace(criteria=[{"id": "a", "source": "s", "on": list(replay.START), "steps": steps}]), {}
        cfg, real = SimpleNamespace(clients={c: c for c in replay.START}), json.dumps(steps)

        def started(argv, **_):
            n = ("mobile.py" in argv[1], argv[-1] == "admin")
            return subprocess.CompletedProcess(argv, 0, f"LOGGED_IN x: {'serial emulator-5560' if n[0] else 'devtools port 7780-k'} account h{n[0]:d}{n[1]:d}\n")

        class Client(verify.Client):
            others = False   # the game shows another player

            def __init__(self, name, argv):
                self.name = name

            def unread(self, *steps):
                return ""

            def call(self, tool, arguments):
                calls.append((self.name, tool, arguments))
                me = "someone" if self.others else names[self.name]
                return True, {"get_fc": {"joined": True, "members": [{"name": me}]}, "run_batch": {"steps": [{"text": me}]}}.get(tool, {})

            def close(self):
                pass

        def played():
            calls.clear()
            with mock.patch.object(verify.facts, "config", return_value=cfg), mock.patch.object(verify.facts, "changes", return_value={"x": change}), \
                    mock.patch.object(verify, "Client", Client), mock.patch.dict(os.environ, on), contextlib.redirect_stdout(io.StringIO()) as out:
                return verify.main(["x"]), out.getvalue()
        calls, names = [], {"desktop": "h00", "admin": "h01", "mobile": "h10", "mobile_admin": "h11"}
        with mock.patch.object(replay.subprocess, "run", started):
            on = {k: v for c in replay.START for k, v in replay.client("x", c, {}, "its promise", 1).items()}
        self.assertEqual((0, 12), (played()[0], len(calls)))
        for client, name in names.items():
            where = {"serial": "emulator-5560"} if "mobile" in client else {"port": "7780-k"}   # and the account is no argument
            self.assertEqual([(client, "enter_input", {**where, "text": name}),
                              (client, "run_batch", {**where, "steps": [{"tool": "type_chat", "arguments": {"text": f"I am {name}!"}}]}), (client, "get_fc", where)], [c for c in calls if c[0] == client])
        self.assertEqual(real, json.dumps(steps))
        with mock.patch.object(Client, "others", True):
            code, out = played()
        self.assertEqual((1, 4), (code, out.count("FAIL ")))
        self.assertIn("step 2 run_batch: steps has no {'text': 'h01'}", out)
        on = {f"HD_{c.upper()}": '{"port": "7780-k"}' for c in names}
        code, out = played()
        self.assertEqual((75, []), (code, calls))   # nobody's name is typed as written
        self.assertIn("desktop: its account is not given", out)

    def test_a_scenario_player_that_ends_on_its_own_error_refuses_no_change(self):   # it read a newer hd.yaml: 34 changes were "played" in 15 min
        changes = {s: SimpleNamespace(criteria=[{"id": s, "steps": [{}]}]) for s in "ab"}
        state = tempfile.TemporaryDirectory()
        self.addCleanup(state.cleanup)
        os.makedirs(os.path.join(state.name, os.path.basename(os.getcwd())))   # a server's own, where a replay that could not run leaves its log
        with mock.patch.multiple(replay.server, built=mock.DEFAULT, up=mock.DEFAULT, down=mock.DEFAULT, STATE=state.name, logs=lambda name: ""), \
                mock.patch.object(replay.desktop, "stop"), mock.patch.object(replay.mobile, "stop"), mock.patch.object(replay, "client", return_value={}), \
                PROMISED(), mock.patch.object(replay.facts, "config"), mock.patch.object(replay.facts, "changes", return_value=changes), \
                mock.patch.object(replay.subprocess, "run", return_value=subprocess.CompletedProcess([], 1, "")) as ran, \
                mock.patch.dict(os.environ, HD_LIVE="l"), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(75, replay.main(["a", "b"]))
        self.assertEqual(1, ran.call_count)

    def test_where_the_terrain_left_the_camera_is_no_setting_a_desktop_keeps(self):   # 1343 or 1344 by the way it came there: five desktops ended for it
        login, shows = desktop.desktop_login, []
        for pitch in 1343, 1344:
            with mock.patch.object(login, "state", return_value={"resized": False, "cameraYaw": 0, "cameraPitch": pitch}), \
                    mock.patch.object(login, "call", side_effect=lambda port, tool, **a: {"set_camera": '{"yaw":0,"pitch":1024}', "list_interfaces": '{"visibleInterfaceIds": [161]}'}.get(tool)):
                shows.append(login.seen("7780-k"))
        self.assertEqual(*shows)
        self.assertEqual({"yaw": 0, "pitch": 1024}, shows[0]["camera"])

    def test_a_desktop_that_keeps_something_of_its_own_gives_way_to_a_new_one(self):
        with tempfile.TemporaryDirectory() as desk:
            os.makedirs(f"{desk}/run/1")
            open(f"{desk}/run/1/owner", "w").write("v10:x 1-1")
            open(f"{desk}/run/1/guard", "w").write(desktop.desktop_login.digest("k"))
            open(f"{desk}/run/1/account", "w").write("h1")
            open(f"{desk}/run/1/first", "w").write('{"resized": false, "camera": {"yaw": 0, "pitch": 1024}}')
            for acts, resized, saved, want in (
                    (["LOGIN_SCREEN", "LOGGED_IN"], False, ["", "7"], "7780-k"),     # its character is removed once its save is written
                    (["LOGIN_SCREEN", "LOGGED_IN"], True, ["7"], "7781-n"),          # the client kept its window mode
                    (["FAILED: the server kept the player in"], False, [], "7781-n")):
                with mock.patch.multiple(desktop, DESK=desk, end=mock.DEFAULT, start=mock.DEFAULT) as on, mock.patch.object(desktop.time, "sleep"), \
                        mock.patch.multiple(desktop.desktop_login, RUN=f"{desk}/run", act=mock.Mock(side_effect=acts), call=mock.DEFAULT, seen=lambda port, first: {"resized": resized, "camera": {"yaw": 0, "pitch": 1024}}), \
                        mock.patch.object(desktop.server, "sql", side_effect=saved) as sql, contextlib.redirect_stderr(io.StringIO()):
                    on["start"].return_value = "7781-n", "h2"
                    self.assertEqual(want, desktop.again("x", "7780-k")[0])
                self.assertEqual((len(saved), want != "7780-k"), (sql.call_count, on["end"].called))
            with mock.patch.multiple(desktop, DESK=desk), mock.patch.object(desktop.desktop_login, "RUN", f"{desk}/run"):
                self.assertRaisesRegex(desktop.Failed, "no desktop of x", desktop.again, "x", "7780-before")

    def test_a_desktop_left_in_a_fight_leaves_it_to_log_out(self):   # a boss that respawned hits a player who cannot die for good
        login = desktop.desktop_login
        for fight, asks, moves in ((False, 1, 0), (True, 2, 1)):
            did = []

            def call(port, name, **args):
                did.append(args.get("text", name))
                return "{}"

            def state(port):   # out once asked with no fight on
                out = did[-1:] == ["invoke_menu_action"] and (not fight or login.AWAY in did)
                return {"gameState": "LOGIN_SCREEN" if out else "LOGGED_IN"}
            with mock.patch.multiple(login, call=call, state=state, ask=mock.DEFAULT), mock.patch.object(login.time, "sleep"):
                self.assertEqual("LOGIN_SCREEN", login.logout("7780-k"))
            self.assertEqual((asks, moves), (did.count("invoke_menu_action"), did.count(login.AWAY)))
            self.assertEqual(moves, sum(x == login.AWAY and y == "wait_for" for x, y in zip(did, did[1:])))   # logged out while its client loads the map there, it was back in a game with no server

    def test_a_login_closes_the_notice_the_last_session_left_and_a_failed_one_says_what_the_page_reads(self):
        login = desktop.desktop_login
        lost, play, kicked = "9\nUnexpected server response", "10\nLoaded world map", "24\nYou were disconnected from the server."
        for pages, submits, enters, want in (
                ([play], True, 1, "LOGGED_IN"),
                ([lost, play], True, 2, "LOGGED_IN"),
                ([kicked], True, 1, "FAILED: Enter does not close login page 24 | You were disconnected from the server."),   # a click alone does
                ([play], False, 1, "FAILED: Enter started no login: login page 10 | Loaded world map")):
            keys, at = [], list(pages)

            def call(port, name, key):   # Enter closes a notice, or is the one key of Play
                keys.append(at[0])
                if len(at) > 1:
                    at.pop(0)
            with mock.patch.multiple(login, call=call, ask=lambda port, path: at[0], inventory=lambda port: "LOGGED_IN",
                                     state=lambda port: {"gameState": "LOGGED_IN" if submits and keys[-1:] == [play] else "LOGIN_SCREEN"}):
                self.assertEqual(want, login.act("7780-k", "login"))
            self.assertEqual(enters, len(keys))

    def test_a_scenario_logs_out_in_the_middle_and_goes_on_as_the_same_character(self):
        listed = {"tools": json.load(open(os.path.join(verify.ROOT, "mcp", "devtools-snapshot.json")))["tools"]}
        client = verify.Client.__new__(verify.Client)
        client.ask = lambda method, params: listed if method == "tools/list" else {"content": [{"type": "text", "text": "{}"}]}
        steps, login, did = [{"tool": "get_status"}, {"tool": "relog"}], verify.desktop_login, []
        client.name = "admin"
        self.assertEqual("", client.unread(steps))
        self.assertIn("step 1.1: relog is a step of its own", client.unread([{"tool": "run_batch", "arguments": {"steps": [{"tool": "relog"}]}}]))
        client.name = "mobile"
        self.assertEqual("", client.unread(steps))
        self.assertIn("step 1: relog is a step of its own", client.unread([{"tool": "relog", "expect": {}}]))
        for got, want in (("", ""), ("FAILED: the app died", "step 2 relog: FAILED: the app died")):
            with mock.patch.object(verify.mobile, "relog", side_effect={"emulator-5560": got}.get):
                self.assertEqual(want, verify.replay(client, {"serial": "emulator-5560"}, steps))
        with mock.patch.object(verify.mobile, "relog", side_effect=verify.server.Failed("its server does not run")), self.assertRaisesRegex(verify.NoClient, "does not run, step 2"):
            verify.replay(client, {"serial": "emulator-5560"}, steps)
        with mock.patch.multiple(login, token=lambda port: did.append("in") or "LOGGED_IN", logout=lambda port, away: did.append(("out", away)) or "LOGIN_SCREEN"):
            self.assertEqual("", verify.replay(client, {"port": "7780-k"}, steps))
        self.assertEqual([("out", False), "in"], did)   # a fight that keeps it in is waited for, not left by a teleport
        with mock.patch.object(login, "logout", return_value="FAILED: kept in"):
            self.assertEqual("step 2 relog: FAILED: kept in", verify.replay(client, {"port": "7780-k"}, steps))

    def test_a_desktop_logged_out_holds_no_chatbox_of_its_old_gameframe(self):   # its scripts sent the next character's login a chat filter
        login = desktop.desktop_login
        for at, asked in (("LOGGED_IN", ["/window/fixed", "Logout", "/chatbox/closed"]), ("LOGIN_SCREEN", ["/chatbox/closed"])):
            for closes, want in ((True, "LOGIN_SCREEN"), (False, "FAILED: devtools endpoint on 7780-k: /chatbox/closed: 500")):   # one that keeps it is not used again
                did = []

                def ask(port, path):
                    did.append(path)
                    if path == "/chatbox/closed" and not closes:
                        raise login.Refused(f"{path}: 500")
                with mock.patch.multiple(login, call=lambda port, name, **args: did.append(args["option"]), ask=ask,
                                         state=lambda port: {"gameState": "LOGIN_SCREEN" if "Logout" in did else at}), mock.patch.object(login.time, "sleep"):
                    self.assertEqual(want, login.act("7780-k", "logout"))
                self.assertEqual(asked, did)

    def test_a_desktop_is_for_what_its_server_is_for_else_for_the_session_that_starts_it(self):
        me = f"{os.getpid()} {desktop.store.pid_start(os.getpid())}"
        with tempfile.TemporaryDirectory() as desk, mock.patch.multiple(desktop, DESK=desk, compiled=lambda: ("", ""), listening=set, launch=mock.DEFAULT, foreign=lambda n: [], sign_in=lambda *a: ("", "")), \
                mock.patch.object(desktop.memory, "starting", return_value=contextlib.nullcontext()), \
                mock.patch.multiple(desktop.desktop_login, act=lambda *a: "LOGGED_IN", seen=lambda port: {}), mock.patch.object(desktop.store, "sweep") as sweep:
            for label, session, who, want in (("7 8", os.getpid(), "", ("", "7 8")), ("", os.getpid(), "x", ("x", me)), ("", 0, "", ("", ""))):
                with mock.patch.object(desktop.server, "labels", return_value={"hd.revision": "243", "hd.https": "1", "hd.owner": label}), mock.patch.object(desktop.hook, "claude", return_value=(session, "")):
                    desktop.start("live", who=who)
                self.assertEqual((*want, ""), desktop.every()[-1][2:])
            sweep.assert_called_once_with(os.getpid())   # a sweep waits for its end; a server's own process has one since `up`
            self.assertEqual(([("2", f"{desk}/run/2")], 3), (desktop.mine("live", "x"), len(desktop.mine("live"))))
            os.remove(f"{desk}/run/2/owner")
            os.mkdir(f"{desk}/run/2/owner")   # one that cannot be read is not taken for no desktop
            self.assertRaisesRegex(desktop.Failed, "desktop 2: whose it is cannot be read", desktop.stop, "live")

    def test_a_name_that_is_no_number_beside_the_desktops_stops_none_of_them(self):
        with tempfile.TemporaryDirectory() as desk, mock.patch.multiple(desktop, DESK=desk, listening=set, marked=lambda n: []):
            os.makedirs(f"{desk}/run/npc-data-read-542")
            self.assertEqual([], desktop.every())
            self.assertEqual("1", desktop.claim("x", "", "", "")[0])
            self.assertEqual(["1"], [n for n, *_ in desktop.every()])
            desktop.stop("x")
            self.assertEqual(["npc-data-read-542"], os.listdir(f"{desk}/run"))

    def test_a_desktop_that_takes_the_place_of_the_administrators_is_another_account(self):
        """A replay stops its one and starts the other: under the same number, the member logged in to the character the administrator had moved."""
        with tempfile.TemporaryDirectory() as desk, mock.patch.multiple(desktop, DESK=desk, compiled=lambda: ("", ""), listening=set, launch=mock.DEFAULT, foreign=lambda n: [], sign_in=lambda *a: ("", ""), marked=lambda n: []), \
                mock.patch.object(desktop.memory, "starting", return_value=contextlib.nullcontext()), mock.patch.multiple(desktop.desktop_login, act=lambda *a: "LOGGED_IN", seen=lambda port: {}), \
                mock.patch.object(desktop.server, "labels", return_value={"hd.revision": "243", "hd.https": "1", "hd.owner": "7 8"}), mock.patch.object(desktop.server, "sql"):
            admin = desktop.start("x", True)[1]
            desktop.stop("x")
            member = desktop.start("x")[1]
        self.assertEqual((admin[-1], False), (member[-1], admin == member))

    def test_a_desktop_can_be_for_a_script_too(self):   # its session, the orchestrator's, lives for days
        me, script = (f"{pid} {desktop.store.pid_start(pid)}" for pid in (os.getpid(), os.getppid()))
        with tempfile.TemporaryDirectory() as desk, mock.patch.multiple(desktop, DESK=desk, compiled=lambda: ("", ""), listening=set, launch=mock.DEFAULT, foreign=lambda n: [], sign_in=lambda *a: ("", "")), \
                mock.patch.object(desktop.memory, "starting", return_value=contextlib.nullcontext()), \
                mock.patch.multiple(desktop.desktop_login, RUN=f"{desk}/run", act=lambda *a: "LOGGED_IN", seen=lambda port: {}, there=lambda port: True), mock.patch.object(desktop.store, "sweep") as sweep, \
                mock.patch.object(desktop.hook, "claude", return_value=(os.getpid(), "")), mock.patch.object(desktop.room, "hold"), contextlib.redirect_stdout(io.StringIO()) as said:
            for label, how, want in (("", "live for", ("", me, script)), ("", "live admin as x for", ("x", me, script)), ("7 8", "x for", ("", "7 8", script))):
                sweep.reset_mock()
                with mock.patch.object(desktop.server, "labels", return_value={"hd.revision": "243", "hd.https": "1", "hd.owner": label}), mock.patch.object(desktop.server, "sql"):
                    self.assertEqual(0, desktop.main(["start", *how.split(), str(os.getppid())]), said.getvalue())
                self.assertEqual(want, desktop.every()[-1][2:])
                self.assertIn(mock.call(os.getppid()), sweep.call_args_list)   # a sweep waits for its end
            with mock.patch.object(desktop, "start", return_value=("", "")) as start, mock.patch.object(desktop.desktop_login, "act", return_value="FAILED"), \
                    mock.patch.object(desktop, "end"), contextlib.redirect_stderr(io.StringIO()):
                desktop.again("live", "7781-k")
                start.assert_called_once_with("live", False, "x", script)
                start.reset_mock()
                gone = subprocess.Popen(["true"])
                gone.wait()
                for pid in (str(gone.pid), "", "0", "x"):
                    self.assertEqual(2, desktop.main(["start", "live", "for", pid]))
                start.assert_not_called()

    def test_a_desktop_answers_the_run_that_started_it_alone(self):   # REQUIREMENTS H5: a script typed ::invclear on the desktop that had got its port
        """The endpoint's own filter, before a plugin that answers anyone, on a port two runs had one after the other."""
        with tempfile.TemporaryDirectory() as t:
            open(f"{t}/Plugin.java", "w").write(PLUGIN)
            subprocess.run(["javac", "-nowarn", "--add-exports", "jdk.httpserver/sun.net.httpserver=ALL-UNNAMED", "--add-exports", "java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED",
                            "-d", t, f"{t}/Plugin.java", os.path.join(desktop.HERE, "DevtoolsOwner.java")], check=True, capture_output=True)
            number, = server.free_ports(1)
            guard = f"{t}/run/{int(number) - 7779}/guard"
            os.makedirs(os.path.dirname(guard))
            open(guard, "w").write(desktop.desktop_login.digest("theirs"))
            batch = json.dumps({"method": "tools/call", "params": {"name": "run_batch", "arguments": {"steps": [
                {"tool": "get_status"}, {"tool": "wait_for", "arguments": {"timeoutMs": 60000}}, {"tool": "wait_for", "arguments": {"condition": "ticks"}}]}}})
            p = subprocess.Popen(["java", "--add-exports", "jdk.httpserver/sun.net.httpserver=ALL-UNNAMED", "-Dcom.sun.net.httpserver.HttpServerProvider=DevtoolsOwner",
                                  f"-Dosrstest.devtools={number}:{guard}", "-cp", t, "Plugin", str(number), batch], stdout=subprocess.PIPE, text=True)
            self.addCleanup(lambda: (p.kill(), p.wait(), p.stdout.close()))
            self.assertEqual("up 85000\n", p.stdout.readline())   # it gives a batch what the bridge does, less its margin

            def asked(port, method="tools/call"):
                return json.dumps(bridge.post("http://127.0.0.1:7780/mcp", method, {"name": "type_chat", "arguments": {"text": "::invclear", "port": port}}))
            with mock.patch.object(desktop.desktop_login, "RUN", f"{t}/run"):
                self.assertIn("acted", asked(f"{number}-theirs"))
                self.assertEqual("acted", desktop.desktop_login.call(f"{number}-theirs", "type_chat", text="::invclear"))
                for stale in (number, f"{number}-mine", f"{number}-{open(guard).read()}"):   # its port alone, its own desktop of before, what the port's guard file holds
                    self.assertIn("answers only the desktop's own key", asked(stale))
                    self.assertRaises(desktop.desktop_login.Gone, desktop.desktop_login.call, stale, "type_chat", text="::invclear")
                    self.assertIn("FAILED", desktop.desktop_login.act(stale, "logout"))
                self.assertIn("acted", json.dumps(bridge.post(f"http://127.0.0.1:{number}/mcp", "tools/list", {})))   # what tools there are is no run's

    def test_a_desktops_logins_share_one_decoded_cache(self):   # RSProx decoded one a login: 37 logins held 6.7 GB
        cache = """package net.rsprox.cache;
public class OldSchoolCache {
    final int index;
    public OldSchoolCache(int index) { this.index = index; }
    public int hashCode() { return index; }
    public boolean equals(Object o) { return o instanceof OldSchoolCache && ((OldSchoolCache) o).index == index; }
}"""
        blob = """package net.rsprox.proxy.binary;
import net.rsprox.cache.OldSchoolCache;
public class BinaryBlob {
    static OldSchoolCache login(int index) { return %s; }
    public static void main(String[] a) { System.out.println((login(1) == login(1)) + " " + (login(1) == login(2))); }
}"""
        exports = ["--add-exports", "jdk.httpserver/sun.net.httpserver=ALL-UNNAMED", "--add-exports", "java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED"]
        for makes, says in ("new OldSchoolCache(index)", "true false"), ("null", "REFUSING"):   # an RSProx that makes it elsewhere is seen, not run
            with tempfile.TemporaryDirectory() as t:
                for f, text in {"OldSchoolCache": cache, "BinaryBlob": blob % makes}.items():
                    with open(f"{t}/{f}.java", "w") as to:
                        to.write(text)
                subprocess.run(["javac", "-nowarn", *exports, "-d", f"{t}/c", f"{t}/OldSchoolCache.java", f"{t}/BinaryBlob.java", os.path.join(desktop.HERE, "DevtoolsOwner.java")], check=True, capture_output=True)
                with open(f"{t}/m", "w") as to:
                    to.write("Premain-Class: DevtoolsOwner\nCan-Retransform-Classes: true\n")
                subprocess.run(["jar", "cfm", f"{t}/owner.jar", f"{t}/m", "-C", f"{t}/c", "."], check=True)
                self.assertIn(says, subprocess.run(["java", f"-javaagent:{t}/owner.jar", "-cp", f"{t}/c", "net.rsprox.proxy.binary.BinaryBlob"], capture_output=True, text=True).stdout)

    def test_a_live_runs_serial_is_not_given_to_another(self):   # adb asks no caller who it is
        with self.one_phone() as one, mock.patch.object(mobile.store, "connect"), mock.patch.object(mobile.facts, "checks", lambda c: {f"check-{c}"}), \
                mock.patch.object(mobile.store, "live_runs") as runs:
            def serial(who):
                d = one.start(who)
                got = open(f"{d}/serial").read()
                os.kill(pid := one.launcher(d), 9)
                os.waitpid(pid, 0)   # until it has ended it holds the lock, and a start of its own run is refused, not made to wait
                return got
            runs.return_value = [{"change": "a"}, {"change": "b"}]
            self.assertEqual(["emulator-5560", "emulator-5562", "emulator-5560", "emulator-5564", "emulator-5562"], [serial(x) for x in ("a", "b", "a", "check-a", "b")])
            runs.return_value = [{"change": "b"}]   # a has ended: nothing of it names a phone any more
            self.assertEqual("emulator-5560", serial("b"))

    def test_what_is_said_is_compared_as_a_reader_sees_it(self):
        said = {"text": "for I am<br>the <col=ff0000>Doomsayer</col>! I roam", "options": [{"text": "Yes."}, {"text": "No."}]}
        self.assertEqual("", verify.differs({"text": "I am the Doomsayer!", "options": [{"text": "No."}]}, said))
        self.assertIn("without 'the Doomsayers'", verify.differs({"text": "the Doomsayers"}, said))
        self.assertIn("options has no", verify.differs({"options": [{"text": "Maybe."}]}, said))

    def test_a_wait_after_a_walk_is_met_by_what_came_on_arrival(self):
        class Client:   # counts as the devtools' wait_for does: a change since the last action's start or the last wait's end
            at, var, mark = 3200, 0, 0

            def call(self, tool, given):
                if tool == "walk_to":
                    self.mark = self.var
                if tool == "get_client_state":   # on its way at the first look; the var changes as it arrives
                    self.at += 5
                    self.var = int(self.at >= 3210)
                    return True, {"worldX": self.at, "worldY": 3200}
                if tool != "wait_for":
                    return True, "Walking"
                met, self.mark = given["condition"] == "at_tile" or self.var != self.mark, self.var
                return True, {"met": met}
        walk, changed = {"tool": "walk_to", "arguments": {"x": 3210, "y": 3200}}, {"tool": "wait_for", "arguments": {"condition": "var", "type": "varp", "id": 1}}
        with mock.patch.object(verify.time, "sleep"):
            self.assertEqual("", verify.replay(Client(), {}, [walk, changed]))
            self.assertIn("step 3 wait_for: never happened", verify.replay(Client(), {}, [walk, changed, changed]))   # the walk's, once
            with mock.patch.object(verify, "WALK", 0):
                self.assertEqual("step 1 walk_to: Walking", verify.replay(Client(), {}, [walk, changed]))   # it never got there

    def test_a_wait_lasts_as_long_as_it_asks(self):   # the client cuts each at 60 s and says nothing: a message 101 ticks away was met by chance
        class Client:
            now = 0

            def call(self, tool, given):
                asked.append(given)
                waits = min(given.get("timeoutMs", 10000), verify.WAIT, max(comes - self.now, 0))
                self.now += waits
                return True, {"met": self.now >= comes, "waitedMs": waits}
        for ms, comes, want, calls in ((180000, 170000, "", [180000, 120000, 60000]), (120000, 60600, "", [120000, 60000]), (90000, 95000, "never happened", [90000, 30000]),
                                       (60000, 60600, "never happened", [60000]), (None, 10600, "never happened", [None]), (120000, 500, "", [120000])):
            with self.subTest(ms=ms, comes=comes):
                asked, step = [], {"tool": "wait_for", "arguments": {"condition": "chat_message", "textContains": "x", **({"timeoutMs": ms} if ms else {})}}
                why = verify.replay(Client(), {"port": "7-k"}, [step])
                self.assertTrue(want in why if want else why == "", why)
                self.assertEqual(calls, [a.get("timeoutMs") for a in asked])
                self.assertEqual({("7-k", "x")}, {(a["port"], a["textContains"]) for a in asked})
        with mock.patch.object(Client, "call", return_value=(False, "Error: gone")) as call:   # an error is no wait
            self.assertIn("gone", verify.replay(Client(), {}, [step]))
            call.assert_called_once()

    def test_a_wait_that_cannot_be_asked_again_asks_for_no_more_than_the_client_waits(self):
        client = verify.Client.__new__(verify.Client)
        client.ask = lambda method, params: json.load(open(os.path.join(verify.ROOT, "mcp", "devtools-snapshot.json")))

        def wait(ms, **given):
            return {"tool": "wait_for", "arguments": {"timeoutMs": ms, **given}}
        chat, ticks, xp = {"condition": "chat_message", "textContains": "x"}, {"condition": "ticks", "value": 150}, {"condition": "xp", "skill": "ATTACK", "amount": 9}
        self.assertEqual("", client.unread([wait(180000, **chat), wait(60000, **ticks), wait(60000, **xp), {"tool": "run_batch", "arguments": {"steps": [wait(60000, **chat)]}}]))
        self.assertIn("step 1.1: wait_for chat_message waits 60000 ms at most in a run_batch", client.unread([{"tool": "run_batch", "arguments": {"steps": [wait(60001, **chat)]}}]))
        for given in ticks, xp:
            self.assertIn(f"step 1: wait_for {given['condition']} waits 60000 ms at most and counts from its own call", client.unread([wait(60001, **given)]))

    def test_a_wait_that_never_came_inside_a_batch_is_named_not_read_past(self):
        wait = {"tool": "wait_for", "arguments": {"condition": "at_tile", "x": 3226, "y": 3218}}
        steps = [{"tool": "run_batch", "arguments": {"steps": [{"tool": "walk_to"}, wait, {"tool": "get_status"}]}, "expect": {"failed": 0, "steps": [{"result": {"content": [{"text": "3228"}]}}]}}]
        for met, tile, want in ((False, 3222, "step 1 run_batch: its step 2 wait_for: never happened"), (True, 3222, "step 1 run_batch: steps has no"), (True, 3228, "")):
            said = [{"ok": True, "result": {"content": [{"type": "text", "text": t}]}} for t in ("Clicked viewport", json.dumps({"met": met}), json.dumps({"worldX": tile}))]
            client = mock.Mock(call=mock.Mock(return_value=(True, {"failed": 0, "steps": said})))
            why = verify.replay(client, {}, steps)
            self.assertTrue(why.startswith(want) if want else why == "", why)

    def test_a_batched_wait_expected_not_to_come_passes_and_no_other_does(self):
        def played(expect, *mets):
            waits = [{"tool": "wait_for", "arguments": {"condition": "container", "itemId": 1931 + n, "value": 2}} for n in range(len(mets))]
            said = [{"step": n, "tool": "wait_for", "ok": True, "result": {"content": [{"type": "text", "text": json.dumps({"condition": "container", "met": met, "waitedMs": 2000}, indent=1)}]}}
                    for n, met in enumerate(mets)]
            client = mock.Mock(call=mock.Mock(return_value=(True, {"stepsRun": len(mets), "failed": 0, "steps": said})))
            return verify.replay(client, {}, [{"tool": "run_batch", "arguments": {"steps": waits}, "expect": {"steps": expect}}])

        def wait(met, **named):
            return {"tool": "wait_for", "ok": True, "result": {"content": [{"text": ['"met"', met]}]}, **named}
        self.assertEqual(played([wait("false")], False), "")   # as client-devtools-wait-container-already-held asks it
        self.assertEqual(played([wait("false")], True, False), "")
        self.assertEqual(played([wait("false", step=0), wait("false", step=1)], False, False), "")
        self.assertIn("steps has no", played([wait("false")], True))   # expected not to come, and it came
        for expect in ([], [wait("true")], [{"tool": "wait_for", "ok": True}]):   # none of these says the wait is not met
            self.assertIn("its step 1 wait_for: never happened", played(expect, False))
        for named, other in ((0, 2), (1, 1)):   # the one expected excuses no other of its batch
            why = played([wait("false", step=named)], False, False)
            self.assertIn(f"its step {other} wait_for: never happened", why)
            self.assertNotIn(f"its step {named + 1} ", why)
        self.assertIn("its step 2 wait_for", played([wait("false")], False, False))   # one item, two waits: it names neither


if __name__ == "__main__":
    unittest.main()
