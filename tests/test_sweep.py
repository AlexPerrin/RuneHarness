"""An image, a worktree or a branch exists only while something names it (REQUIREMENTS H7): the sweep over a docker that is one file."""
import json
import os
import shutil
import subprocess
import sys
import time

from tests.sandbox import ROOT, Sandbox
import store

DOCKER = """#!/usr/bin/env python3
import json, os, sys
path, a = os.environ["SANDBOX"] + "/docker.json", sys.argv[1:]
d = json.load(open(path))
on = d.get("servers", {})   # name: owner
if a[0] == "ps" and "label=hd.stack" in a: print("\\n".join(f"{n}|" for n in on))
elif a[0] == "ps" and "label=osrs-mcp.client" in a: pass
elif a[0] == "inspect" and a[-1].startswith("server-of-"): print(json.dumps({"hd.owner": on[a[-1][10:]]}))
elif a[:2] == ["volume", "ls"]: print("\\n".join(x for x in d.get("volumes", []) if x not in d["mounted"]))
elif a[0] == "volume" and "-f" in a: pass   # a server's own
elif a[0] == "volume":
    if a[2] in d["mounted"]: sys.exit("volume is in use")
    d["volumes"].remove(a[2]); print(a[2])
    json.dump(d, open(path, "w"))
elif a[:2] == ["rm", "-v"]:
    d["exited"].remove(a[2]); d["containers"] = [x for x in d["containers"] if x.split("|")[-1] != a[2]]; print(a[2])
    json.dump(d, open(path, "w"))
elif "status=exited" in a: print("\\n".join(d.get("exited", [])))
elif "dangling=true" in a: print("\\n".join(d.get("nameless", {})))
elif a[0] == "inspect" and a[-1].startswith("sha256:"): print(d["nameless"][a[-1]])
elif a[0] == "rmi" and a[1].startswith("sha256:"):
    del d["nameless"][a[1]]; print("Deleted: " + a[1])
    json.dump(d, open(path, "w"))
elif a == ["ps", "-a", "--format", "{{.Image}}"]: print("\\n".join(x.split("|")[0] for x in d["containers"]))
elif a[0] == "rm":
    del on[a[-1][10:]]   # a fault when it is gone already
    json.dump(d, open(path, "w"))
elif a[0] == "ps": print("\\n".join(d["containers"]))
elif a[0] == "images": print("\\n".join(d["images"]))
elif a[0] == "rmi" and len(a) == 2:
    if any(x.split("|")[0] == a[1] for x in d["containers"] + d["late"]): sys.exit("conflict: a container uses it")
    d["images"].remove(a[1]); print("Untagged: " + a[1])
    json.dump(d, open(path, "w"))
else: sys.exit(f"the sweep has no business with docker {a}")
"""
SWEEP = f"import sys; sys.path[:0] = [{str(ROOT / 'stack')!r}, {str(ROOT / 'harness')!r}]; import store, sweep; print(sweep.images(store.live_runs(store.connect())))"
OTHERS = ["osrs-openrune:live", "osrs-openrune:" + "a" * 40, "server:latest", "other/server:" + "a" * 40, "postgres:16", "<none>:<none>"]


class Sweep(Sandbox):
    def setUp(self):
        super().setUp()
        (self.d / "bin").mkdir()
        (self.d / "bin/docker").write_text(DOCKER)
        (self.d / "bin/docker").chmod(0o755)
        self.env["PATH"] = f"{self.d}/bin:{os.environ['PATH']}"
        (self.d / "state").mkdir(exist_ok=True)
        (self.d / "state/steps.jsonl").write_text("")

    def docker(self, trees, containers=(), late=()):
        """late: containers made once the sweep has listed them."""
        both = [f"{name}:{t}" for t in trees for name in ("server", "osrs-mcp")]
        (self.d / "docker.json").write_text(json.dumps({"images": both + OTHERS, "containers": list(containers), "late": list(late)}))

    def step(self, name, tree, repo="server"):
        with open(self.d / "state/steps.jsonl", "a") as f:
            f.write(json.dumps({"repo": repo, "name": name, "tree": tree, "step": "check", "result": "passed"}) + "\n")

    def left(self) -> set:
        """The trees that still have an image after a sweep; every other image is there."""
        r = subprocess.run([sys.executable, "-c", SWEEP], env=self.env, capture_output=True, text=True)
        self.said = r.stdout + r.stderr
        images = json.loads((self.d / "docker.json").read_text())["images"]
        self.assertEqual(OTHERS, [x for x in images if x in OTHERS])
        return {x.split(":")[1] for x in images if x not in OTHERS}

    def test_only_a_tree_something_names_keeps_its_images(self):
        live = self.git("server", "rev-parse", "refs/remotes/fork/staging^{tree}")
        t = {k: f"{n:040x}" for n, k in enumerate(("nothing", "runs", "stopped", "relabelled", "first", "last", "closed", "landing", "library"), 1)}
        (self.server / "code.txt").write_text("of revision 242\n")
        self.git("server", "commit", "-qam", "older")
        self.git("server", "branch", "revision/242")   # a kept revision's server
        t["revision"] = self.git("server", "rev-parse", "revision/242^{tree}")
        self.change("open")
        self.change("shut")
        self.change("lib", "library")
        self.step("check-open", t["first"])
        self.step("check-open", t["last"])
        self.step("check-shut", t["closed"])
        self.step("land-open", t["landing"])
        self.step("check-library-lib", t["library"])
        self.step("check-open", t["nothing"], repo="client")
        self.hd("close", "shut", "not wanted")
        self.docker([live, *t.values()], [f"server:{t['runs']}|{t['runs']}", f"osrs-mcp:{t['stopped']}|", f"0123abcd|{t['relabelled']}", "postgres:16|"])
        self.assertEqual({live, *(t[k] for k in ("runs", "stopped", "relabelled", "last", "library", "revision"))}, self.left())
        self.assertEqual("8", self.said.strip())
        self.left()
        self.assertEqual("0", self.said.strip())

    def test_a_trees_clientscripts_go_with_its_images_and_what_live_reads_stays(self):
        live, gone, alone, held = self.git("server", "rev-parse", "refs/remotes/fork/staging^{tree}"), "1" * 40, "2" * 40, "3" * 40
        top = self.d / "state/clientscripts"
        for t in (live, gone, alone, held):
            (top / t).mkdir(parents=True)
            (top / t / "a.cs2").write_text(t)
        (top / "live").symlink_to(live)
        self.docker([live, gone], [f"server:{held}|{held}"])
        self.left()
        self.assertEqual("2", self.said.strip())
        self.assertEqual({live, held, "live"}, set(os.listdir(top)))
        self.assertEqual(live, (top / "live/a.cs2").read_text())

    def test_a_scratch_folder_goes_with_its_run(self):
        code = SWEEP.split("print(")[0] + "import os; [store.start_run(store.connect(), x, 'dev', 'code', os.getppid(), os.urandom(4).hex()) for x in sys.argv[1:]]; [store.scratch(r) for r in store.live_runs(store.connect())]; print(*sweep.scratch())"
        sweep = lambda *start: subprocess.run([sys.executable, "-c", code, *start], env=self.env, capture_output=True, text=True, check=True).stdout.split()
        self.change("x")
        self.assertEqual([], sweep("x", "y"))
        (self.d / "state/scratch/x-1/t.py").write_text("")
        self.hd("stop", "x")
        self.assertEqual(["x-1"], sweep())
        self.assertEqual(["y-2"], os.listdir(self.d / "state/scratch"))
        self.assertEqual([], sweep("x"))   # the next run of x has a folder of its own
        self.assertEqual({"y-2", "x-3"}, set(os.listdir(self.d / "state/scratch")))

    def owned(self, *names):
        """Servers of a process that runs, with a mobile each."""
        owner = subprocess.Popen(["sleep", "300"])
        self.addCleanup(lambda: (owner.kill(), owner.wait()))
        mark = f"{owner.pid} {store.pid_start(owner.pid)}"
        self.docker([])
        d = json.loads((self.d / "docker.json").read_text())
        (self.d / "docker.json").write_text(json.dumps({**d, "servers": dict.fromkeys(names, mark)}))
        for n in names:
            (self.d / "state/stack" / n / "mobile").mkdir(parents=True)
            (self.d / "state/stack" / n / "mobile/owner").write_text(mark)
        return owner, mark.split()

    def desk(self, **owners):
        """Desktops, each with a JVM, on a Windows of scripts that do no more than list JVMs and end one."""
        for path, does in (("jdk/bin/jps.exe", 'cat "$SANDBOX/desk/jvms"'), ("system32/taskkill.exe", 'sed -i "/^$4 /d" "$SANDBOX/desk/jvms"')):
            f = self.d / "desk" / path
            f.parent.mkdir(parents=True)
            f.write_text(f"#!/bin/sh\n{does}\n")
            f.chmod(0o755)
        for n, owner in owners.items():
            d = self.d / "desk/run" / n[1:]
            (d / "home").mkdir(parents=True)
            (d / "launch.log").write_text("logout")
            (d / "owner").write_text(owner)
        (self.d / "desk/jvms").write_text("99 RuneLite -Dother\n" + "".join(f"1{n[1:]} L -Dosrstest.marker=osrs-test-run{n[1:]}\n" for n in owners))

    def desktops(self) -> tuple:
        """The desktops left, and the JVMs: the user's own is 99."""
        jvms = {x.split()[0] for x in (self.d / "desk/jvms").read_text().splitlines()}
        self.assertIn("99", jvms)
        left = set(os.listdir(self.d / "desk/run"))
        self.assertEqual({"99"} | {"1" + n for n in left}, jvms)
        return left

    def test_a_desktop_goes_with_its_owner_whatever_became_of_its_server(self):
        _, mark = self.owned("up")
        lives, gone = " ".join(mark), f"{mark[0]} 1"   # a pid given to another process since
        self.desk(n1=f"v10:down {gone}", n2=f"v10:down {lives}", n3=f"v10:up {gone}", n4=f"v10:up {lives}",
                  n5=f"v10:down {mark[0]}-1798334189965455501", n6=f"v10:up {mark[0]}-1798334189965455501",   # the older record
                  n7="v10:down 0 0", n8="v10:up 0 0", n9="")   # a person's; one being claimed
        said = self.sweeps().communicate(timeout=60)[0]
        self.assertEqual({"2", "4", "6", "8", "9"}, self.desktops(), said)
        for line in ("desktop 1 of down: its process is gone", "desktop 3 of up: its process is gone", "desktop 5 of down: its server is gone", "desktop 7 of down: its server is gone"):
            self.assertIn(f"swept    {line}\n", said)

    def test_a_desktop_goes_when_the_run_it_was_started_as_ends(self):
        self.owned("live")
        lives = f"{os.getpid()} {store.pid_start(os.getpid())}"
        code = SWEEP.split("print(")[0] + "import os; [store.start_run(store.connect(), x, 'dev', 'code', os.getppid(), x) for x in 'xy']"
        subprocess.run([sys.executable, "-c", code], env=self.env, check=True)
        self.desk(n1=f"v10:live {lives} x", n2=f"v10:live {lives} y", n3=f"v10:live {lives}", n4=f"v10:x-more {lives}")
        self.sweeps().communicate(timeout=60)
        self.assertEqual({"1", "2", "3", "4"}, self.desktops())
        self.change("x")
        self.hd("stop", "x")
        self.assertIn("desktop 1 of live: its run has ended", self.sweeps().communicate(timeout=60)[0])
        self.assertEqual({"2", "3"}, self.desktops())

    def test_a_desktop_goes_with_the_script_it_was_started_for_though_its_session_lives(self):
        _, server_is = self.owned("live", "x")
        script = subprocess.Popen(["sleep", "300"])
        self.addCleanup(lambda: (script.kill(), script.wait()))
        mark = [str(script.pid), str(store.pid_start(script.pid))]
        lives, script_is = f"{os.getpid()} {store.pid_start(os.getpid())}", " ".join(mark)
        self.desk(n1=f"v10:live {lives}  {script_is}", n2=f"v10:live {lives} a {script_is}", n3=f"v10:x {lives}  {script_is}", n4=f"v10:live 0 0  {script_is}",
                  n5=f"v10:live {lives}", n6=f"v10:live {lives}  {lives}", n7=f"v10:live {server_is[0]} 1  {lives}")   # the last: its session is gone, its script not
        self.sweeps().communicate(timeout=60)
        self.assertEqual({"1", "2", "3", "4", "5", "6"}, self.desktops())
        waits = self.sweeps(*mark)
        script.kill()
        self.assertIn("desktop 1 of live: its process is gone", waits.communicate(timeout=60)[0])
        self.assertEqual({"5", "6"}, self.desktops())

    def test_a_desktop_of_a_server_a_process_holds_stays_until_it_ends(self):
        self.owned()
        self.desk(n1="v10:x 1 1")
        holds = subprocess.Popen([sys.executable, "-c", f"import sys; sys.path.insert(0, {str(ROOT / 'harness')!r}); import room; room.hold('server-of-x'); print(1, flush=True); sys.stdin.read()"],
                                 env=self.env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        holds.stdout.readline()
        self.sweeps().communicate(timeout=60)
        self.assertEqual({"1"}, self.desktops())
        holds.communicate()
        self.sweeps().communicate(timeout=60)
        self.assertEqual(set(), self.desktops())

    def servers(self) -> list:
        return list(json.loads((self.d / "docker.json").read_text())["servers"])

    def sweeps(self, *a):
        return subprocess.Popen([sys.executable, str(ROOT / "stack/sweep.py"), *a], env=self.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

    def test_what_a_killed_process_left_goes_when_it_ends_and_one_sweep_waits_for_it(self):
        owner, mark = self.owned("x")
        two = [self.sweeps(*mark), self.sweeps(*mark)]
        end = time.time() + 30
        while all(p.poll() is None for p in two):   # the second has nothing to wait for
            self.assertLess(time.time(), end)
            time.sleep(0.05)
        waits, = [p for p in two if p.poll() is None]
        self.assertEqual(["x"], self.servers())
        owner.kill()   # not reaped: it has ended all the same
        self.assertIn("server-of-x: its process is gone", waits.communicate(timeout=30)[0])
        self.assertEqual(([], []), (self.servers(), os.listdir(self.d / "state/stack/x/mobile")))
        [p.communicate() for p in two if p is not waits]

    def test_two_sweeps_at_once_remove_each_thing_once(self):
        owner, _ = self.owned("x", "y")
        owner.kill()
        said = [p.communicate(timeout=60)[0] for p in [self.sweeps(), self.sweeps()]]
        self.assertEqual(2, sum("swept    server-of-" in x for x in "".join(said).splitlines()), said)
        self.assertNotIn("Traceback", "".join(said))
        self.assertEqual([], self.servers())

    def test_a_server_a_process_holds_is_not_swept(self):   # its name is being given to a new one
        owner, _ = self.owned("x", "y")
        owner.kill()
        holds = subprocess.Popen([sys.executable, "-c", f"import sys; sys.path.insert(0, {str(ROOT / 'harness')!r}); import room; room.hold('server-of-x'); print(1, flush=True); sys.stdin.read()"],
                                 env=self.env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        holds.stdout.readline()
        self.sweeps().communicate(timeout=60)
        self.assertEqual(["x"], self.servers())
        holds.communicate()
        self.sweeps().communicate(timeout=60)
        self.assertEqual([], self.servers())

    def test_a_fact_that_cannot_be_read_removes_nothing(self):
        tree = "1" * 40
        self.docker([tree])
        (self.d / "state/steps.jsonl").unlink()
        self.assertEqual({tree}, self.left())
        (self.d / "state/steps.jsonl").write_text("")
        self.git("server", "update-ref", "-d", "refs/remotes/fork/staging")
        self.assertEqual({tree}, self.left())

    def test_what_earlier_versions_left_goes_and_nothing_a_container_or_another_project_has(self):
        old = "4" * 40
        theirs = ["gradle-build-cache", "rsprox-gradle", "server-of-live", "server-of-live-before", "osrs-openrune_openrune-pgdata", "empathy_pgdata", "gradle-6", "gradle-other", "f" * 64]
        ours = ["gradle", "gradle-1", "gradle-filestore-filestore-cs2-group-name-hash", "or-cache-store", "or-cache-store-8ded5fe4f8af", "or-dl", "1e9bcb7cc699" + "0" * 52]
        kept = ["osrs-openrune:live", "gradle:8.14.3-jdk21", "gradle/build-cache-node:21.2", "postgres:16-alpine", "other/or:1", "<none>:<none>"]
        nameless = {"sha256:" + x * 64: y for x, y in (("a", '["/app/server/bin/app"]'), ("b", '["sh","-c","exec java $JAVA_OPTS -jar server.jar"]'), ("c", '["/__cacert_entrypoint.sh"]'), ("d", "null"))}
        (self.d / "docker.json").write_text(json.dumps({
            "images": [*kept, f"or:{old}_c4ec", f"osrs-openrune:{old}-c048", "osrs-openrune:rollback-4e32f9858d01", "osrs-rsps-test:241"], "late": [],
            "containers": ["osrs-openrune:live|", f"osrs-openrune:{old}-c048|boot-{old}-c048"], "exited": ["osrs-openrune", f"boot-{old}-c048", "boot-other"],
            "volumes": theirs + ours + ["gradle-2"], "mounted": ["gradle-2", "gradle-build-cache"], "nameless": nameless}))
        said = self.sweeps().communicate(timeout=60)[0]
        left = json.loads((self.d / "docker.json").read_text())
        self.assertEqual((kept, theirs + ["gradle-2"], ["osrs-openrune", "boot-other"], ["sha256:" + x * 64 for x in "cd"]),
                         (left["images"], left["volumes"], left["exited"], list(left["nameless"])), said)
        self.assertEqual(1 + 4 + 2 + len(ours), said.count("swept    "), said)
        self.assertIn("swept    volume gradle-1: an earlier version's\n", said)

    def test_a_tree_a_process_uses_stays_until_it_ends(self):
        tree, other = "1" * 40, "2" * 40
        self.docker([tree, other])
        holds = subprocess.Popen([sys.executable, "-c", f"import sys; sys.path.insert(0, {str(ROOT / 'harness')!r}); import room; room.hold({tree!r}); print(1, flush=True); sys.stdin.read()"],
                                 env=self.env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        holds.stdout.readline()
        self.assertEqual({tree}, self.left())
        holds.communicate()
        self.assertEqual(set(), self.left())

    def test_an_image_a_container_took_meanwhile_stays(self):
        tree = "1" * 40
        self.docker([tree], late=[f"server:{tree}|{tree}"])
        self.left()
        self.assertIn(f"server:{tree}", json.loads((self.d / "docker.json").read_text())["images"])

    def test_a_landing_holds_its_tree_from_its_check_to_its_deploy(self):
        """Its images are made by the replay, a process that has ended when the deploy asks for them."""
        ask = f"{sys.executable} -c \"import sys; sys.path.insert(0, '{ROOT}/harness'); import room\nwith room.unheld(sys.argv[1]) as free: print(free)\" $(git -C {self.d}/server rev-parse \"$HD_LIVE^{{tree}}\") >> {self.d}/free; "
        self.write_config(deploy=ask + f'echo "$HD_LIVE" > {self.d}/running')
        self.passed("x", a_txt="1\n")
        self.land("x")
        self.assertEqual("False\n", (self.d / "free").read_text())

    def trees(self, before="") -> list:
        """The lines of a sweep of worktrees, `before` run in its process first."""
        code = SWEEP.split("print(")[0] + before + "\nprint(*sweep.worktrees(store.live_runs(store.connect())), sep='\\n')"
        r = subprocess.run([sys.executable, "-c", code], env=self.env, capture_output=True, text=True)
        self.assertEqual(0, r.returncode, r.stderr)
        return r.stdout.split("\n")[:-1] if r.stdout.strip() else []

    def there(self) -> set:
        return set(os.listdir(self.d / "server/.worktrees"))

    def branches(self) -> set:
        return {x.removeprefix("dev/") for x in self.git("server", "for-each-ref", "--format=%(refname:short)", "refs/heads/dev").splitlines()}

    def closed(self, *slugs, push=True):
        for s in slugs:
            self.change(s)
            self.commit(s, **{s + "_txt": "1\n"})
            if push:
                self.git("server", "push", "-q", "fork", f"dev/{s}")
            self.hd("close", s, "not wanted")

    def test_the_worktree_and_branch_of_a_landed_or_closed_change_go(self):
        self.passed("landed", a_txt="1\n")
        self.land("landed")
        self.closed("shut")
        self.change("open")
        self.commit("open", b_txt="1\n")
        self.git("server", "push", "-q", "fork", "dev/open")
        self.git("server", "worktree", "add", "-q", "-b", "dev/mine", ".worktrees/mine", "main")   # no change's
        self.git("server", "worktree", "lock", "--reason", "landed shut", ".worktrees/mine")
        (self.d / "server/.worktrees/landed/x.pyc").write_text("")
        (self.d / "server/.git/info/exclude").write_text("*.pyc\n")
        self.assertEqual(4, sum(x.startswith("swept ") for x in self.trees()))
        self.assertEqual(({"open", "mine"}, {"open", "mine"}), (self.there(), self.branches()))
        self.assertEqual([], self.trees())

    def test_a_worktree_with_work_no_remote_has_is_named_and_stays(self):
        self.closed("edited", "untracked", "proof")
        self.closed("committed", push=False)
        (self.d / "server/.git/info/exclude").write_text("evidence/\n")
        w = self.d / "server/.worktrees"
        (w / "edited/code.txt").write_text("mine\n")
        (w / "untracked/new").write_text("mine\n")
        (w / "proof/evidence").mkdir()
        (w / "proof/evidence/a.txt").write_text("mine\n")
        for _ in range(2):   # every sweep names them
            lines = self.trees()
            self.assertEqual(4, len(lines), lines)
            for name, why in (("edited", "uncommitted: code.txt"), ("untracked", "uncommitted: new"), ("proof", "uncommitted: evidence/"), ("committed", "unpushed: ")):
                self.assertTrue(any(x.startswith(f"kept     {w}/{name}: {why}") for x in lines), (name, lines))
        self.assertEqual({"edited", "untracked", "proof", "committed"}, self.there())
        self.git("server", "worktree", "remove", w / "committed")
        self.trees()
        self.assertIn("committed", self.branches())   # its commit is nowhere else

    def test_what_a_live_run_or_a_landing_uses_stays_and_a_members_branch(self):
        self.closed("run", "held")
        self.passed("member", a_txt="1\n")
        self.land("member")
        f = self.d / "changes/member/change.md"
        f.write_text(f.read_text().replace("---\n", "---\nfeature: feat/x\n", 1))
        holds = subprocess.Popen([sys.executable, "-c", f"import sys; sys.path.insert(0, {str(ROOT / 'harness')!r}); import room; room.hold({str(self.d / 'server/.worktrees/held')!r}); print(1, flush=True); sys.stdin.read()"],
                                 env=self.env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        holds.stdout.readline()
        self.trees("import os; store.start_run(store.connect(), 'run', 'dev', 'code', os.getpid(), 'a')")
        self.assertEqual(({"run", "held"}, {"run", "held", "member"}), (self.there(), self.branches()))
        holds.communicate()
        self.trees()   # the run's session has ended
        self.assertEqual((set(), {"member"}), (self.there(), self.branches()))

    def test_a_landing_holds_the_worktree_it_makes(self):
        ask = f"{sys.executable} -c \"import os, sys; sys.path.insert(0, '{ROOT}/harness'); import room\nwith room.unheld(os.getcwd()) as free: print(free)\" >> {self.d}/free; exit 0"
        self.write_config(check=ask)
        self.passed("x", a_txt="1\n")
        self.land("x", "--check")
        self.assertEqual("False\n", (self.d / "free").read_text())

    def made(self) -> set:
        """The worktrees land.py made that are there."""
        return {x for x in self.there() if x.startswith(("land-", "check-", "premise", "deploy"))}

    def test_a_refused_landing_goes_once_its_change_is_closed_with_what_was_committed_there(self):
        self.passed("x", code_txt="one\nX\nthree\n")
        self.land("x")
        self.change("y")
        self.commit("y", code_txt="one\nY\nthree\n", BAD="1\n")
        self.assertIn("FAIL land/conflict", self.land("y", "--check", ok=1))
        w = self.d / "server/.worktrees/check-y"
        (w / "code.txt").write_text("one\nX and Y\nthree\n")
        self.git(w, "commit", "-qam", "resolved")
        self.assertIn("FAIL lint/bad", self.land("y", "--check", ok=1))
        edits = lambda: self.git("server", "for-each-ref", "--format=%(refname)", "refs/land")
        self.trees()
        self.assertEqual(({"check-y"}, "refs/land/y"), (self.made(), edits()))   # its change is open
        self.hd("close", "y", "not wanted")
        self.trees()
        self.assertEqual((set(), ""), (self.made(), edits()))

    def test_a_refused_landing_of_several_goes_once_each_is_landed_or_closed(self):
        self.passed("a", BAD="1\n")
        self.passed("b", b_txt="1\n")
        self.land("a", "b", ok=0)   # b lands alone
        self.assertEqual({"land-a-b", "land-a"}, self.made())
        self.trees()
        self.assertEqual({"land-a-b", "land-a"}, self.made())   # a is open
        self.hd("close", "a", "not wanted")
        self.trees("import os; store.start_run(store.connect(), 'b', 'dev', 'code', os.getpid(), 'a')")
        self.assertEqual({"land-a-b"}, self.made())   # a live run of b
        self.trees()
        self.assertEqual(set(), self.made())

    def test_a_refused_packages_worktree_goes_once_no_open_change_makes_it(self):
        self.change("x", feature="feat/x")
        self.commit("pr-feat-x-server", branch="feat/x", BAD="1\n")
        self.land("pr-feat-x-server", "--check", ok=1)
        self.trees()
        self.assertEqual({"check-pr-feat-x-server"}, self.made())   # its dev reads the logs there
        self.hd("close", "x", "not wanted")
        self.trees()
        self.assertEqual(set(), self.made())

    def test_a_refused_librarys_landing_goes_in_the_servers_repo_too(self):
        self.cfg["drives"].append("library")
        (self.d / "hd.yaml").write_text(json.dumps(self.cfg))
        self.passed("x", "library", BADSERVER="1\n")
        self.land("x", ok=1)
        made = lambda: self.made() | {x for x in os.listdir(self.d / "library/.worktrees") if x != "x"}
        self.trees()
        self.assertEqual({"land-library-x", "land-x"}, made())
        self.hd("close", "x", "not wanted")
        self.trees()
        self.assertEqual(set(), made())

    def test_a_refused_ref_goes_once_live_holds_its_commit(self):
        self.commit("up", BAD="1\n")
        self.git("server", "push", "-q", "origin", "dev/up:main")
        self.git("server", "fetch", "-q", "origin")
        self.land("--from", "refs/remotes/origin/main", "--repo", "server", ok=1)
        self.trees()
        self.assertEqual({"land-ref-refs-remotes-origin-main"}, self.made())
        self.git("server", "push", "-q", "fork", "dev/up:staging")
        self.git("server", "fetch", "-q", "fork")
        self.trees()
        self.assertEqual(set(), self.made())

    def test_a_killed_landing_goes_and_one_whose_folder_is_gone_is_made_again(self):
        self.passed("x", a_txt="1\n")
        kill = f"import os, signal, sys; sys.path.insert(0, {str(ROOT / 'harness')!r}); import land; land.merge = lambda *a: os.kill(os.getpid(), signal.SIGKILL); sys.argv = ['land.py', 'x']; land.main()"
        dies = lambda: self.assertEqual(-9, subprocess.run([sys.executable, "-c", kill], env=self.env).returncode)
        dies()
        shutil.rmtree(self.d / "server/.worktrees/land-x")
        dies()
        self.trees()
        self.assertEqual({"land-x"}, self.made())
        self.hd("close", "x", "not wanted")
        self.trees()
        self.assertEqual(set(), self.made())
        self.assertNotIn("land-x", self.git("server", "worktree", "list"))
