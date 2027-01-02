"""What a client replay refuses in the device's log."""
import contextlib
import io
import json
import os
import select
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path[:0] = [str(Path(__file__).resolve().parent.parent / d) for d in ("stack", "harness")]
import client_replay  # noqa: E402
import desktop  # noqa: E402
import memory  # noqa: E402
import server  # noqa: E402



def promising(fits=lambda promise: True, **k):
    """Memory that is there at once, and for the probe's desktop too where `fits` says so."""
    return mock.patch.multiple(memory, promised=lambda *a, **how: contextlib.nullcontext("a promise"), fits=fits, **k)


LOG = """12-26 01:12:54.1  100  200 I osrsrl-host: plugin started: Quest Helper
12-26 01:12:54.2  100  200 E osrsrl-host: uncaught exception in event subscriber
12-26 01:12:54.2  100  200 E osrsrl-host: java.lang.NullPointerException: ModelData.cloneColors()
12-26 01:12:54.2  100  200 E osrsrl-host: \tat Cheerer.zoinkwizOutfit
12-26 01:13:00.0  100  200 E osrsrl-host: uncaught exception in event subscriber
12-26 01:13:00.0  100  200 E osrsrl-host: java.lang.NullPointerException: ModelData.cloneColors()
"""


class Thrown(unittest.TestCase):
    def test_an_exception_the_host_caught_is_one_fail_line_and_a_clean_log_none(self):
        self.assertEqual(client_replay.thrown(LOG), ["FAIL client/exception uncaught exception in event subscriber: java.lang.NullPointerException: ModelData.cloneColors() -> the plugin host's log must be clean on a new install"])
        self.assertEqual(client_replay.thrown(LOG.splitlines()[0]), [])


class Revision(unittest.TestCase):
    def test_a_tree_of_another_revision_is_played_on_a_server_of_its_own_and_never_on_the_named_one(self):
        def played(build, live="243", branch=True, code=0):
            """(the exit code, the servers brought up, played on and gone)."""
            did = []
            def of_revision(rev, name):
                if not branch:
                    raise server.Failed(f"no server of revision {rev}")
                return f"tree-{rev}"
            with tempfile.TemporaryDirectory(prefix="check-") as d, contextlib.chdir(d), contextlib.redirect_stdout(io.StringIO()), \
                    mock.patch.multiple(server, STATE=d, labels=lambda name: {"hd.revision": live} if live else {}, of_revision=of_revision,
                                        up=lambda name, tree, owner: did.append(("up", name, tree, owner)), down=lambda name: did.append(("down", name))), \
                    mock.patch.object(desktop, "stop", lambda name: did.append(("no desktop", name))), \
                    mock.patch.object(client_replay, "play", lambda name, slugs, own=False: did.append(("play", name, *slugs, *["own"] * own)) or code):
                if build:
                    Path("store.sha256").write_text(f"{'0' * 64}  {build}/base.apk\n{'1' * 64}  {build}/split_config.arm64_v8a.apk\n")
                own = os.path.basename(d)
                return client_replay.main("live", ["--release"]), [tuple("OWN" if x == own else x for x in step) for step in did]
        live = [("play", "live", "--release")]
        self.assertEqual(played("243.1"), (0, live))
        self.assertEqual(played(""), (0, live))   # a tree that names no build
        self.assertEqual(played("242.3", live=""), (0, live))   # no server there: play says so
        self.assertEqual(played("242.3", code=1), (1, [("no desktop", "OWN"), ("up", "OWN", "tree-242", os.getpid()), ("play", "OWN", "--release", "own"), ("down", "OWN")]))
        self.assertEqual(played("242.3", branch=False), (75, [("no desktop", "OWN"), ("down", "OWN")]))


class Released(unittest.TestCase):
    def test_a_release_must_start_again_and_install_over_itself_with_a_clean_log(self):
        sys.modules.setdefault("mobile", type(sys)("mobile")).win = lambda p: p

        class Login:
            package, container = "pkg", "server-of-x"

            def __init__(self, got): self.got, self.at = iter(got), "LOGGED_IN"

            def run(self, browser=False):
                self.at = next(self.got)
                return self.at

            def left(self, since):
                assert self.at == "LOGGED_IN", "a player that never logged in is never logged out"
                return True
        adb = lambda log, install="Success": lambda *a: log if a[0] == "logcat" else install if a[0] == "install" else ""
        self.enterContext(mock.patch.object(server, "place", return_value="a line"))
        self.assertEqual(client_replay.as_released(adb(""), Login(["LOGGED_IN", "LOGGED_IN"]), "a.apk"), [])
        said = client_replay.as_released(adb(LOG, "Failure [INSTALL_FAILED_UPDATE_INCOMPATIBLE]"), Login(["FAILED: the app died"]), "a.apk")
        self.assertEqual([l.split(" ", 2)[1] for l in said], ["client/restart", "client/upgrade", "client/exception"])


class Sampled(unittest.TestCase):
    SOCKETS = "T\n   1: 0100007F:ADCE 0100007F:AA4A 01 00000000:00000000 03:00001412 00000000 10234        0 0 3 0000000000000000\n"

    def test_a_replay_whose_phone_has_no_uid_for_its_app_is_refused_and_not_recorded(self):
        def played(listed):
            adb = lambda *a: listed if "packages" in a else "nothing of a name" if "grep" in a[-1] else self.SOCKETS if a[1] == "cat" else ""
            phone = types.SimpleNamespace(start=lambda *a, **k: ("emulator-5560", "h1m"), stop=lambda *a, **k: None, directory=lambda name, who: f"{name}/{who}",
                                          package=lambda d: "org.example.app", ALLOWED=("api.runelite.net",))
            with tempfile.TemporaryDirectory() as d, contextlib.chdir(d), mock.patch.dict(sys.modules, mobile=phone, mobile_login=types.SimpleNamespace(device=lambda serial: adb)), \
                    mock.patch.dict(os.environ), mock.patch.object(server, "STATE", d), contextlib.redirect_stdout(io.StringIO()) as said:
                os.makedirs("build/check")
                return client_replay.play("live", []), os.path.exists("network-sampled"), "FAIL client/network no socket of the app" in said.getvalue()
        self.assertEqual((0, True, False), played("package:org.example.app uid:10234\n"))
        for listed in "", "package:org.example.app.beta uid:10234\n", "package:org.example.app uid:10230\n":
            with self.subTest(listed=listed):
                self.assertEqual((1, False, True), played(listed))

    def test_a_tree_that_changes_the_gate_on_plugins_requests_is_sampled_once(self):
        sampled = []
        adb = lambda *a: "package:org.example.app uid:10234\n" if "packages" in a else "nothing of a name" if "grep" in a[-1] else self.SOCKETS if a[1] == "cat" else ""
        phone = types.SimpleNamespace(start=lambda *a, sample, **k: sampled.append(sample) or ("emulator-5560", "h1m"), stop=lambda *a, **k: None,
                                      directory=lambda name, who: who, package=lambda d: "org.example.app", ALLOWED=())

        def twice():
            """Whether each of two replays of the tree as it is was sampled."""
            sampled.clear()
            self.assertEqual([0, 0], [client_replay.play("live", []) for _ in range(2)])
            return sampled[:]
        with tempfile.TemporaryDirectory() as d, contextlib.chdir(d), mock.patch.dict(sys.modules, mobile=phone, mobile_login=types.SimpleNamespace(device=lambda serial: adb)), \
                mock.patch.dict(os.environ), mock.patch.object(server, "STATE", d), contextlib.redirect_stdout(io.StringIO()):
            os.makedirs("build/check")
            self.assertEqual([True, False], twice())
            for f in "net/runelite/host/NetGuard.java", "net/runelite/host/NetScan.java", "okhttp3/internal/http/RealInterceptorChain.java":
                path = Path("host/src", f)
                path.parent.mkdir(parents=True, exist_ok=True)
                for text in "class A {}", "class B {}":
                    with self.subTest(file=f, text=text):
                        path.write_text(text)
                        self.assertEqual([True, False], twice())
            Path("host/src/Other.java").write_text("class A {}")
            self.assertEqual([False, False], twice())
            Path("host/src/net/runelite/host/NetGuard.java").unlink()   # a tree no sample has passed yet
            self.assertEqual([True, False], twice())


class Account(unittest.TestCase):
    def test_each_scenario_is_played_with_an_account_of_its_own(self):
        given, accounts, refused = [], iter("23456"), False
        changes = {"a": types.SimpleNamespace(criteria=[{"id": i, "on": ["mobile"], "steps": [{}]} for i in ("one", "two")]), "b": types.SimpleNamespace(criteria=[{"id": "one", "on": ["mobile"], "steps": [{}]}])}

        def verify_run(argv, env, **_):
            given.append((argv[-1], json.loads(env["HD_MOBILE"])))
            return subprocess.CompletedProcess([], int(refused), "FAIL x\n" if refused else "ok\n")
        phone = types.SimpleNamespace(start=lambda *a, **k: ("emulator-5560", "h1m"), again=lambda *a: ("emulator-5560", f"h{next(accounts)}m"), stop=lambda *a, **k: None)
        with tempfile.TemporaryDirectory() as d, contextlib.chdir(d), mock.patch.dict(sys.modules, mobile=phone, mobile_login=types.SimpleNamespace(device=lambda serial: lambda *a: "")), \
                mock.patch.dict(os.environ), mock.patch.object(server, "STATE", d), mock.patch.object(client_replay, "network_inputs", return_value="i"), \
                mock.patch.object(client_replay.subprocess, "run", verify_run), mock.patch("facts.config"), mock.patch("facts.changes", return_value=changes), contextlib.redirect_stdout(io.StringIO()):
            os.makedirs("build/check")
            Path("network-sampled").write_text("i\n")
            self.assertEqual(0, client_replay.play("live", ["a", "b"]))
            refused, os.environ["HD_PREMISE"] = True, "1"
            self.assertEqual(1, client_replay.play("live", ["a", "b"]))
        self.assertEqual(["a/one@mobile", "b/one@mobile"], [one for one, _ in given[3:]])   # a premise asks to a change's first refusal
        self.assertEqual([(one, {"serial": "emulator-5560", "account": who}) for one, who in (("a/one@mobile", "h1m"), ("a/two@mobile", "h2m"), ("b/one@mobile", "h3m"))], given[:3])

    def test_only_on_a_server_of_its_own_is_the_probe_and_who_a_scenario_names_so_an_administrator(self):
        did = []

        def verify_run(argv, env, **_):
            did.append((argv[-1], sorted(k for k in env if k.startswith("HD_MOBILE"))))
            return subprocess.CompletedProcess([], 0, "ok\n")
        phone = types.SimpleNamespace(start=lambda *a, admin=False, **k: did.append(("start", admin)) or ("emulator-5560", "h1m"), stop=lambda *a, **k: None,
                                      again=lambda name, who="", admin=False: did.append(("again", admin)) or ("emulator-5560", "h2m"))
        changes = {s: types.SimpleNamespace(criteria=[{"id": "one", "on": on, "steps": [{}]}]) for s, on in (("a", ["mobile", "mobile_admin"]), ("b", ["mobile"]), ("c", ["mobile_admin"]))}

        def played(*slugs, own):
            did.clear()
            return client_replay.play("x", list(slugs), own), did[:]
        env = {k: v for k, v in os.environ.items() if not k.startswith("HD_MOBILE")}
        with tempfile.TemporaryDirectory() as d, contextlib.chdir(d), mock.patch.dict(sys.modules, mobile=phone, mobile_login=types.SimpleNamespace(device=lambda serial: lambda *a: "")), \
                mock.patch.dict(os.environ, env, clear=True), mock.patch.object(server, "STATE", d), mock.patch.object(client_replay, "network_inputs", return_value="i"), \
                mock.patch.object(client_replay.subprocess, "run", verify_run), mock.patch("facts.config"), mock.patch("facts.changes", return_value=changes), \
                mock.patch.object(client_replay, "probe", lambda *a: did.append("probe") or ["ok"]), promising(), contextlib.redirect_stdout(io.StringIO()) as said:
            os.makedirs("build/check")
            Path("network-sampled").write_text("i\n")
            self.assertEqual((0, [("start", False)]), played(own=True))   # a tree without a probe
            os.makedirs("tools")
            Path("tools/api-probe.sh").touch()
            self.assertEqual((0, [("start", True), "probe"]), played(own=True))
            self.assertEqual((0, [("start", False), "probe"]), played(own=False))
            self.assertEqual((0, [("start", False), ("a/one@mobile", ["HD_MOBILE"]), ("again", True), ("a/one@mobile_admin", ["HD_MOBILE_ADMIN"]),
                                  ("again", False), ("b/one@mobile", ["HD_MOBILE"]), ("again", True), "probe"]), played("a", "b", own=True))
            self.assertEqual((0, [("start", True), ("c/one@mobile_admin", ["HD_MOBILE_ADMIN"]), ("again", True), "probe"]), played("c", own=True))
            self.assertEqual((0, [("start", False), ("b/one@mobile", ["HD_MOBILE"]), ("again", False), "probe"]), played("b", own=False))
            self.assertNotIn("administrator", said.getvalue())
            self.assertEqual((75, []), played("b", "c", own=False))   # the named server's accounts outlive the replay
        self.assertIn("c/one@mobile_admin: no account of the server x is made an administrator", said.getvalue())

    def test_the_probe_starts_at_a_first_login_when_a_scenario_was_played_and_the_log_before_it_is_read(self):
        did, log = [], []

        def verify_run(argv, env, **_):
            did.append(("plays", json.loads(env["HD_MOBILE"])["account"]))
            log[:] = LOG.splitlines(True)   # what the scenario threw
            return subprocess.CompletedProcess([], 0, "ok\n")

        def again(*a):
            did.append("again")
            log.clear()   # as a start does
            return "emulator-5560", "h2m"
        phone = types.SimpleNamespace(start=lambda *a, **k: ("emulator-5560", "h1m"), again=again, stop=lambda *a, **k: None)
        changes = {"a": types.SimpleNamespace(criteria=[{"id": "one", "on": ["mobile"], "steps": [{}]}])}
        with tempfile.TemporaryDirectory() as d, contextlib.chdir(d), mock.patch.dict(sys.modules, mobile=phone, mobile_login=types.SimpleNamespace(device=lambda serial: lambda *a: "".join(log))), \
                mock.patch.dict(os.environ), mock.patch.object(server, "STATE", d), mock.patch.object(client_replay, "network_inputs", return_value="i"), \
                mock.patch.object(client_replay.subprocess, "run", verify_run), mock.patch("facts.config"), mock.patch("facts.changes", return_value=changes), \
                mock.patch.object(client_replay, "probe", lambda *a: did.append("probe") or ["ok"]), promising(), contextlib.redirect_stdout(io.StringIO()) as said:
            os.makedirs("build/check")
            os.makedirs("tools")
            Path("tools/api-probe.sh").touch()
            Path("network-sampled").write_text("i\n")
            self.assertEqual(0, client_replay.play("live", []))
            self.assertEqual(["probe"], did)   # no scenario: the app is as its start left it
            did.clear()
            self.assertEqual(1, client_replay.play("live", ["a"]))
        self.assertEqual([("plays", "h1m"), "again", "probe"], did)
        self.assertIn("FAIL client/exception", said.getvalue())

    def test_where_the_probes_desktop_has_no_memory_any_more_the_phone_goes_and_the_probe_alone_is_played_on_another(self):
        did, there, log = [], iter([False, True]), ["clean\n"]

        @contextlib.contextmanager
        def promised(kind, name, who, plays, also):
            did.append(("waits", kind, also, plays))
            yield f"promise {len(did)}"
            did.append("nothing promised")

        def start(name, account, plays, **k):
            self.assertEqual(f"promise {len(did)}", os.environ["HD_PROMISE"])
            did.append("phone")
            accounts.add(account)
            return "emulator-5560", "h1m"
        accounts = set()
        phone = types.SimpleNamespace(start=start, again=lambda *a: did.append("again") or ("emulator-5560", "h2m"), stop=lambda *a, **k: did.append("no phone"))
        changes = {"a": types.SimpleNamespace(criteria=[{"id": i, "on": ["mobile"], "steps": [{}]} for i in ("one", "two")])}
        with tempfile.TemporaryDirectory() as d, contextlib.chdir(d), mock.patch.dict(sys.modules, mobile=phone, mobile_login=types.SimpleNamespace(device=lambda serial: lambda *a: "".join(log))), \
                mock.patch.dict(os.environ), mock.patch.object(server, "STATE", d), mock.patch.object(client_replay, "network_inputs", return_value="i"), \
                mock.patch.object(client_replay.subprocess, "run", lambda argv, **_: did.append(argv[-1]) or subprocess.CompletedProcess([], 0, "ok\n")), mock.patch("facts.config"), \
                mock.patch("facts.changes", return_value=changes), mock.patch.object(client_replay, "probe", lambda *a: did.append("probe") or ["ok"]), \
                mock.patch.multiple(memory, promised=promised, fits=lambda promise: next(there)), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as said:
            os.makedirs("build/check")
            os.makedirs("tools")
            Path("tools/api-probe.sh").touch()
            Path("network-sampled").write_text("i\n")
            self.assertEqual(0, client_replay.play("live", ["a"]))
            self.assertEqual(3, Path("build/check/replay.logcat").read_text().count("clean"))   # of both phones
            self.assertEqual([("waits", "phone", "desktop", 2), "phone", "a/one@mobile", "again", "a/two@mobile", "no phone", "nothing promised",
                              ("waits", "phone", "desktop", 1), "phone", "probe", "no phone", "nothing promised"], did)
            self.assertEqual(2, len(accounts))
            self.assertIn("the phone goes, as Windows no longer has the memory of the API probe's desktop", said.getvalue())
            there, did[:], log[:] = iter([False]), [], [LOG]
            self.assertEqual(1, client_replay.play("live", ["a"]))   # refused already: the probe would change nothing of it
            self.assertEqual(1, did.count("phone"))


# A client replay and a deploy as processes of their own, on a server of `state` whose docker only answers. Each says when it is
# on the server and leaves it at a line of its input.
ACTOR = """
import os, sys, types
sys.path.insert(0, sys.argv[1])
import server
who, server.STATE = sys.argv[2], sys.argv[3]
def on(*a, **k):
    print("on", flush=True)
    sys.stdin.readline()
if who == "replay":
    import client_replay
    def start(*a, **k):
        on()
        raise server.Failed("played")
    sys.modules["mobile"] = types.SimpleNamespace(start=start, stop=lambda *a, **k: None)
    os.chdir(server.STATE)
    client_replay.main("live", [])
else:
    server.sh = lambda *a, **k: ""
    server.built = lambda *a: print("built", flush=True) or "tree"
    server.up = on
    server.deploy("live", server.STATE, "c1", [1, 2, 3])
"""


PROBE = """#!/bin/sh
set -e
ls "$PWD"/re/runelite/*.jar "$PWD"/re/tools/asm.jar > /dev/null
mkdir -p re/host/plugins-extra "$1"
: > re/host/plugins-extra/api-probe.jar
printf 'interface\\tmethod\\tresult\\tnative\\tevidence\\nnet.runelite.api.Client\\ta()V\\tpass\\t\\t\\n' > "$1/api-probe.tsv"
"""


class KeptBuild(unittest.TestCase):
    """A worktree ./check never ran in: the kept build was put there, and re/, which git does not hold, was not."""
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.main, self.w = Path(d.name, "client"), Path(d.name, "client/.worktrees/check-x")
        (self.main / "tools").mkdir(parents=True)
        (self.main / "tools/api-probe.sh").write_text(PROBE)
        (self.main / "tools/api-probe.sh").chmod(0o755)
        for f in ("runelite/api.jar", "tools/asm.jar", "host/plugins-extra/devtools.jar", "out/RuneLight.apk"):
            (self.main / "re" / f).parent.mkdir(parents=True, exist_ok=True)
            (self.main / "re" / f).write_text("")
        for a in (["init", "-q"], ["add", "tools"], ["-c", "user.name=dev", "-c", "user.email=dev@example.invalid", "commit", "-qm", "x"], ["worktree", "add", "-q", "--detach", str(self.w)]):
            subprocess.run(["git", "-C", str(self.main), *a], check=True)
        env = {k: v for k, v in os.environ.items() if k not in ("OSRS_RE", "HD_LIVE", "HD_TREE")}
        env.update(CLIENT_BUILD=str(self.w / "build/check"), API_PROBE=str(self.main / "none"))
        for p in (mock.patch.dict(os.environ, env, clear=True), mock.patch("store.STATE", str(Path(d.name, "state")))):
            p.start()
            self.addCleanup(p.stop)

    def test_its_probe_has_the_store_it_reads_and_writes_nothing_in_it(self):
        for _ in range(2):   # a worktree that has it is left as it is
            self.assertEqual(client_replay.probe(str(self.w), "serial", "x"), ["ok x api@probe 1 of 1 methods pass (1 shown by this run)"])
        self.assertTrue((self.w / "re/host/plugins-extra/api-probe.jar").exists())
        self.assertEqual([p.name for p in (self.main / "re/host/plugins-extra").iterdir()], ["devtools.jar"])
        self.assertFalse((self.w / "re/out").exists())   # a build's own: a ./check run here writes its own

    def test_a_machine_without_the_store_could_not_run(self):
        (self.main / "re/runelite/api.jar").unlink()
        (self.main / "re/runelite").rmdir()
        import server
        with self.assertRaises(server.Failed):
            client_replay.probe(str(self.w), "serial", "x")


class OneAtATime(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.state = d.name

    def actor(self, who):
        p = subprocess.Popen([sys.executable, "-c", ACTOR, str(Path(client_replay.__file__).parent), who, self.state], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.addCleanup(lambda: (p.kill(), p.communicate()))
        if who == "deploy":
            self.assertEqual("built\n", p.stdout.readline())   # whoever plays, it has built
        return p

    def waits(self, p):
        """Until the kernel says the process is blocked on a lock; one that got on the server instead has said so and stands there."""
        while not any(x.split()[1] == "->" and x.split()[5] == str(p.pid) for x in open("/proc/locks")):
            self.assertIsNone(p.poll(), "it ended without waiting")
            self.assertEqual([], select.select([p.stdout], [], [], 0.02)[0], "it is on the server beside the other")

    def on(self, p):
        self.assertEqual("on\n", p.stdout.readline())

    def leaves(self, p):
        p.stdin.write("\n")
        p.stdin.flush()
        p.wait()

    def test_a_deploy_and_a_replay_each_wait_for_the_other_to_end_or_die(self):
        for first, second in (("replay", "deploy"), ("deploy", "replay")):
            for ends in (self.leaves, lambda p: (p.kill(), p.wait())):
                with self.subTest(first=first):
                    a = self.actor(first)
                    self.on(a)
                    b = self.actor(second)
                    self.waits(b)
                    ends(a)
                    self.on(b)
                    self.leaves(b)

    def test_replays_play_side_by_side_and_one_that_comes_after_a_waiting_deploy_goes_after_it(self):
        one, two = self.actor("replay"), self.actor("replay")
        self.on(one), self.on(two)
        deploy = self.actor("deploy")
        self.waits(deploy)
        late = self.actor("replay")
        self.waits(late)
        self.leaves(one), self.leaves(two)
        self.on(deploy)
        self.waits(late)
        self.leaves(deploy)
        self.on(late)


if __name__ == "__main__":
    unittest.main()
