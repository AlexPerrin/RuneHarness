"""An image exists only while something names its tree (REQUIREMENTS H7): the sweep over a docker that is one file."""
import json
import os
import subprocess
import sys

from tests.sandbox import ROOT, Sandbox

DOCKER = """#!/usr/bin/env python3
import json, os, sys
path, a = os.environ["SANDBOX"] + "/docker.json", sys.argv[1:]
d = json.load(open(path))
if a[0] == "ps": print("\\n".join(d["containers"]))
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
        self.assertEqual({live, *(t[k] for k in ("runs", "stopped", "relabelled", "last", "library"))}, self.left())
        self.assertEqual("8", self.said.strip())
        self.left()
        self.assertEqual("0", self.said.strip())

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

    def test_a_fact_that_cannot_be_read_removes_nothing(self):
        tree = "1" * 40
        self.docker([tree])
        (self.d / "state/steps.jsonl").unlink()
        self.assertEqual({tree}, self.left())
        (self.d / "state/steps.jsonl").write_text("")
        self.git("server", "update-ref", "-d", "refs/remotes/fork/staging")
        self.assertEqual({tree}, self.left())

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
