"""Landing: what live holds after a refusal, a race, a kill at each step, a conflict and a revert."""
import fcntl
import json
import subprocess
import sys
import unittest

from tests.sandbox import ROOT, Sandbox, sh

KILL = """
import os, signal, sys
sys.path.insert(0, {harness!r})
import land
real = getattr(land, {step!r})
def dies(*a, **k):
    if {when!r} == "after": real(*a, **k)
    os.kill(os.getpid(), signal.SIGKILL)
setattr(land, {step!r}, dies)
sys.argv = ["land.py", "x"]
land.main()
"""


class Land(Sandbox):
    def killed(self, step, when):
        self.passed("x", a_txt="1\n")
        base = self.live()
        (self.d / "running").write_text(base + "\n")
        r = subprocess.run([sys.executable, "-c", KILL.format(harness=str(ROOT / "harness"), step=step, when=when)], env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, -9, r.stdout + r.stderr)
        pushed = (step, when) in (("push", "after"), ("deploy", "before"), ("deploy", "after"))
        self.assertEqual(self.live() != base, pushed)
        self.git("server", "fetch", "-q", "fork")
        if pushed:   # live is right; only the deployment may be behind
            self.assertEqual("deploy" in self.hd(), (step, when) != ("deploy", "after"))
            self.land("--deploy", "server")
        else:
            self.assertIn("land.py x", self.next("x"))
            self.land("x")
        self.assertEqual(self.at_live("a.txt"), "1")
        self.assertEqual((self.d / "running").read_text().strip(), self.live())
        self.assertEqual(self.next("x"), "")
        self.assertEqual(self.git("server", "log", "--first-parent", "--format=%s", "fork/staging").splitlines(), ["feat: x", "base"])

    def test_a_landing_that_is_stopped_has_said_what_its_command_said(self):
        script = f"import sys; sys.path.insert(0, {str(ROOT / 'harness')!r}); import land; land.run('echo first pass: FAIL a; read end', '/tmp')"
        with subprocess.Popen([sys.executable, "-c", script], env=self.env, stdin=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as p:
            self.assertEqual("first pass: FAIL a\n", p.stderr.readline())   # the command still runs: it waits for a line
            self.assertIsNone(p.poll())
            p.kill()

    def test_two_at_once_both_land(self):
        for s in ("x", "y"):
            self.passed(s, **{f"{s}_txt": "1\n"})
        ps = [subprocess.Popen([sys.executable, ROOT / "harness/land.py", s], env=self.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT) for s in ("x", "y")]
        for p in ps:
            out = p.communicate()[0]
            self.assertEqual(p.returncode, 0, out)
        self.assertEqual((self.at_live("x.txt"), self.at_live("y.txt")), ("1", "1"))
        self.assertEqual((self.d / "running").read_text().strip(), self.live())

    def test_live_moved_under_the_merge_goes_round_again(self):
        """Someone else pushes between the merge and the push: the landing merges with that and checks it."""
        self.passed("x", a_txt="1\n")
        w = self.d / "other"
        sh(self.d, "git", "clone", "-q", "-b", "staging", "server-fork.git", "other", env=self.env)
        (w / "other.txt").write_text("theirs\n")
        sh(w, "git", "add", ".", env=self.env)
        sh(w, "git", "commit", "-qm", "theirs", env=self.env)
        code = KILL.replace('if {when!r} == "after": real(*a, **k)\n    os.kill(os.getpid(), signal.SIGKILL)',
                            'if not hasattr(land, "moved"):\n        land.moved = 1; os.system("git -C {w} push -q origin staging")\n    return real(*a, **k)')
        r = subprocess.run([sys.executable, "-c", code.format(harness=str(ROOT / "harness"), step="push", when="", w=w)], env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual((self.at_live("a.txt"), self.at_live("other.txt")), ("1", "theirs"))
        self.assertEqual(len(set((self.d / "checked").read_text().split())), 2)   # each merge was checked

    def test_a_failed_check_is_a_verdict_and_a_host_fault_is_not(self):
        self.passed("x", BAD="1\n")
        before = self.live()
        self.assertIn("FAIL lint/bad", self.land("x", ok=1))
        self.assertIn("failed at", self.next("x"))
        self.passed("y", down="1\n")
        self.assertIn("could not run", self.land("y", ok=75))
        self.assertIn("land.py y", self.next("y"))
        self.assertEqual(self.live(), before)

    def test_what_a_check_built_is_kept_for_the_replay_and_the_deploy_and_built_again_only_where_it_is_gone(self):
        import json, shutil
        self.cfg["repos"]["server"].update(deploy=f'test -e "$HD_BUILT/built.out" && echo "$HD_LIVE" > {self.d}/running')
        self.cfg["repos"]["server"]["built"] = ["built.out"]
        (self.d / "hd.yaml").write_text(json.dumps(self.cfg))
        self.change("x", criteria=[{"id": "talk", "text": "t", "source": "s", "steps": [{"tool": "get_dialogue", "arguments": {}}]}])
        self.commit("x", a_txt="1\n")
        self.hd("ready", "x")
        self.land("x", "--check")
        self.land("x", "--check")   # the tree's check and replay both passed: nothing runs
        self.assertEqual(len((self.d / "checked").read_text().split()), 1)
        for f in (self.d / "state/ok/server").iterdir():
            if "-" in f.name:
                f.unlink()   # the replay is due again, in a worktree the check never built in
        self.land("x", "--check")
        self.assertEqual(len((self.d / "checked").read_text().split()), 1)   # kept by tree
        self.land("x")
        self.assertEqual(len((self.d / "checked").read_text().split()), 1)
        shutil.rmtree(self.d / "state/built")
        self.land("--deploy", "server")   # its deploy needs what is gone
        self.assertEqual(len((self.d / "checked").read_text().split()), 2)

    def test_a_proposal_is_played_before_it_is_asked_and_counts_once_an_answer_has_put_it_there(self):
        import json
        talk = {"id": "talk", "text": "t", "source": "s", "steps": [{"tool": "get_dialogue", "arguments": {}}]}
        routed = {**talk, "steps": [{"tool": "wait_for", "arguments": {"condition": "ticks", "value": 1}}, *talk["steps"]]}
        self.change("x", criteria=[talk, {"id": "scope", "text": "t", "source": "s", "paths": ["a.txt"]}])
        self.commit("x", a_txt="1\n")
        f, p, told = self.d / "changes/x/criteria.json", self.d / "p.json", self.d / "told"
        # the repo's replay, in place of a server: it refuses the scenario as frozen, and says each play
        read = "import facts, json; print(len(facts.changes(facts.config())['x'].criteria[0]['steps']))"
        self.write_config(replay=f'n=$(PYTHONPATH={ROOT}/harness python3 -c "{read}"); echo $n >> {told}; [ "$n" = 2 ] || {{ echo "FAIL verify/talk@desktop x: a wall"; exit 1; }}; :')
        before, plays = f.read_text(), lambda: told.read_text().split()
        self.assertIn("a wall", self.land("x", "--check", ok=1))
        p.write_text(json.dumps([routed]))
        self.assertIn("not checked by it", self.land("x", "--check", "--propose", p))
        self.assertEqual((f.read_text(), plays()), (before, ["1", "2"]))
        self.assertIn("a wall", self.land("x", "--check", ok=1))   # the frozen list has no pass of it
        self.assertEqual(plays(), ["1", "2", "1"])
        self.land("x", "--propose", p, ok=2)   # nothing lands on one
        self.hd("ask", "x", "a wall", "--option", "f:fix:correct", "--propose", p)
        self.hd("answer", "x", "f")
        self.assertEqual(json.loads(f.read_text())[0], routed)
        self.assertNotIn("not checked by it", self.land("x", "--check"))
        self.assertEqual(plays(), ["1", "2", "1"])   # the same steps on the same tree
        self.hd("ready", "x")
        self.land("x")

    def test_a_build_and_a_replay_stand_where_their_change_does(self):
        """Its best tier as hd sorts, a landing first, then what something waits for; a check's file in the queue is gone with it."""
        self.write_config(replay='echo "$HD_PLACE" >> "$SANDBOX/told"; exit 75; :')
        self.passed("x", code_txt="two\n")
        self.land("x", "--check", ok=75)
        self.land("x", ok=75)
        self.change("y", priority="P1", deps="x")
        self.land("x", "--check", ok=75)
        told = [x.split() for x in (self.d / "told").read_text().splitlines()]
        self.assertEqual([["P2", "1", "1"], ["P2", "0", "1"], ["P1", "1", "0"]], [x[:3] for x in told])
        self.assertEqual(sorted(x[3] for x in told), [x[3] for x in told])
        self.assertEqual([], list((self.d / "slots/queue").iterdir()))

    def test_a_package_waits_for_its_members(self):
        self.change("x", feature="feat/x")
        self.change("y")
        script = f"import sys; sys.path.insert(0, {str(ROOT / 'harness')!r}); import facts; c = facts.config(); print(*[facts.turn(c, facts.changes(c), [s], False)[:6] for s in ('x', 'y', 'none')], sep='|')"
        self.assertEqual("P2 1 0|P2 1 1|P2 1 1", subprocess.run([sys.executable, "-c", script], env=self.env, capture_output=True, text=True).stdout.strip())

    def test_a_replay_is_told_where_the_passes_of_its_tree_are(self):
        self.write_config(replay='echo "$HD_TREE $HD_PASSED" >> "$SANDBOX/told"; exit 75; :')
        self.change("x", criteria=[{"id": "talk", "text": "t", "source": "s", "steps": [{"tool": "get_dialogue", "arguments": {}}]}])
        self.commit("x", a_txt="1\n")
        self.land("x", "--check", ok=75)
        self.land("x", "--check", ok=75)   # it could not run: the same tree is replayed again
        self.commit("x", a_txt="2\n")
        self.land("x", "--check", ok=75)
        told = [x.split() for x in (self.d / "told").read_text().splitlines()]
        self.assertEqual([f"{self.d}/state/ok/server/{tree}-" for tree, _ in told], [at for _, at in told])
        self.assertEqual((told[0], 2), (told[1], len({tree for tree, _ in told})))

    def test_a_tree_that_passed_is_not_checked_twice(self):
        self.change("x")
        self.commit("x", a_txt="1\n")
        self.land("x", "--check")
        self.hd("ready", "x")
        self.judge("x")
        self.land("x")
        self.assertEqual(len((self.d / "checked").read_text().split()), 1)

    def test_a_check_waits_for_a_build_slot_and_a_passed_tree_for_none(self):
        self.change("x")
        self.commit("x", a_txt="1\n")
        (self.d / "slots").mkdir()
        held = [open(self.d / f"slots/build.{i}.lock", "a") for i in (1, 2)]
        for f in held:
            fcntl.flock(f, fcntl.LOCK_EX)
        argv = [sys.executable, str(ROOT / "harness/land.py"), "x", "--check"]
        p = subprocess.Popen(argv, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.assertIn("runs in", p.stderr.readline())   # at its check, and no slot is free
        with self.assertRaises(subprocess.TimeoutExpired):
            p.wait(1.5)
        held[1].close()
        self.assertIn("checked", p.communicate()[0])
        fcntl.flock(again := open(self.d / "slots/build.2.lock", "a"), fcntl.LOCK_EX)
        self.assertIn("checked", self.land("x", "--check"))
        again.close()
        held[0].close()

    def test_a_low_disk_stops_a_build_and_not_what_is_built(self):
        self.change("x")
        self.commit("x", a_txt="1\n")
        config = json.loads((self.d / "hd.yaml").read_text())
        low = lambda gb: (self.d / "hd.yaml").write_text(json.dumps({**config, "disk": "/", "free": gb}))
        low(10**9)
        self.assertIn(f"below {10**9}: no build starts", self.land("x", "--check", ok=75))
        self.assertFalse((self.d / "checked").exists())
        self.assertEqual(1, self.hd().count("disk     "))   # one line, whatever the repos
        low(0)
        self.land("x", "--check")
        low(10**9)
        self.assertIn("checked", self.land("x", "--check"))

    def test_nothing_lands_without_a_current_pass(self):
        self.change("x")
        self.commit("x", a_txt="1\n")
        self.land("x", ok=1)
        self.hd("ready", "x")
        self.land("x", ok=1)
        self.judge("x")
        self.commit("x", a_txt="2\n")
        self.land("x", ok=1)

    def test_a_conflict_resolved_once_is_replayed_at_the_landing(self):
        self.passed("x", code_txt="one\nX\nthree\n")
        self.land("x")
        self.change("y")
        head = self.commit("y", code_txt="one\nY\nthree\n")
        out = self.land("y", "--check", ok=1)
        self.assertIn("FAIL land/conflict code.txt", out)
        w = self.d / "server/.worktrees/check-y"
        (w / "code.txt").write_text("one\nX and Y\nthree\n")
        sh(w, "git", "add", ".", env=self.env)
        sh(w, "git", "commit", "-qm", "resolved", env=self.env)
        self.land("y", "--check")
        self.hd("ready", "y")
        self.judge("y")
        self.land("y")
        self.assertEqual(self.at_live("code.txt"), "one\nX and Y\nthree")
        self.assertEqual(self.git("server", "rev-parse", "dev/y"), head)   # the branch never took staging in

    def on_the_merge(self, slug, commit=True, **files):
        """What a dev does in the worktree of the check, committed there or not. Returns the worktree."""
        w = self.d / f"server/.worktrees/check-{slug}"
        for name, text in files.items():
            (w / name.replace("_", ".")).write_text(text)
        if commit:
            sh(w, "git", "add", *(n.replace("_", ".") for n in files), env=self.env)
            sh(w, "git", "commit", "-qm", "on the merge", env=self.env)
        return w

    def test_what_is_committed_on_a_merge_git_made_by_itself_is_in_the_landing(self):
        """Live moves in the same file and the branch gets a commit meanwhile; the branch itself never holds the edit."""
        lines = [f"l{n}\n" for n in range(20)]
        self.passed("base", long_txt="".join(lines))
        self.land("base")
        self.change("y")
        self.commit("y", BAD="1\n", a_txt="1\n")
        self.assertIn("FAIL lint/bad", self.land("y", "--check", ok=1))
        self.on_the_merge("y", long_txt="".join(lines).replace("l2\n", "mine\n"), new_txt="new\n")
        sh(self.d / "server/.worktrees/y", "git", "rm", "-q", "BAD", env=self.env)
        head = self.commit("y", b_txt="1\n")
        self.passed("z", c_txt="1\n")
        self.land("z")
        self.assertIn("long.txt new.txt", self.land("y", "--check"))
        self.assertIn("committed on its merge with live", self.hd("show", "y"))
        self.hd("ready", "y")
        self.judge("y")
        self.land("y")
        self.assertEqual(("".join(lines).replace("l2\n", "mine\n").strip(), "new", "1", "1"), tuple(map(self.at_live, ("long.txt", "new.txt", "b.txt", "c.txt"))))
        self.assertEqual(head, self.git("server", "rev-parse", "dev/y"))
        self.assertEqual(head, sh(self.d / "server-fork.git", "git", "rev-parse", "staging^2", env=self.env))

    def test_a_resolution_and_an_edit_are_corrected_by_a_later_commit_on_the_merge(self):
        self.passed("x", code_txt="one\nX\nthree\n")
        self.land("x")
        self.change("y")
        self.commit("y", code_txt="one\nY\nthree\n", BAD="1\n")
        self.land("y", "--check", ok=1)
        self.on_the_merge("y", code_txt="one\nwrong\nthree\n", a_txt="1\n")
        self.assertIn("FAIL lint/bad", self.land("y", "--check", ok=1))
        self.on_the_merge("y", code_txt="one\nX and Y\nthree\n")
        w = self.d / "server/.worktrees/check-y"
        sh(w, "git", "rm", "-q", "BAD", env=self.env)
        sh(w, "git", "commit", "-qm", "not wanted", env=self.env)
        self.land("y", "--check")
        self.hd("ready", "y")
        self.judge("y")
        self.land("y")
        self.assertEqual(("one\nX and Y\nthree", "1"), (self.at_live("code.txt"), self.at_live("a.txt")))
        with self.assertRaises(AssertionError):
            self.at_live("BAD")

    def test_an_edit_live_now_conflicts_with_is_refused_and_resolved_there(self):
        self.change("y")
        self.commit("y", BAD="1\n")
        self.land("y", "--check", ok=1)
        self.on_the_merge("y", code_txt="one\nY\nthree\n")
        self.passed("x", code_txt="one\nX\nthree\n")
        self.land("x")
        for _ in range(2):   # nothing committed there: refused again
            self.assertIn("FAIL land/conflict code.txt", self.land("y", "--check", ok=1))
        w = self.on_the_merge("y", code_txt="one\nX and Y\nthree\n")
        self.assertIn("FAIL lint/bad", self.land("y", "--check", ok=1))
        self.assertEqual("one\nX and Y\nthree\n", (w / "code.txt").read_text())

    def test_a_conflict_is_answered_by_a_commit_alone(self):
        """What is typed and not committed is named and kept; one with its markers left, or a file one side removed, is not taken as resolved."""
        self.passed("x", code_txt="one\nX\nthree\n", handlers_txt="one:op1\nx\n")
        self.land("x")
        self.change("y")
        self.commit("y", code_txt="one\nY\nthree\n")
        sh(self.d / "server/.worktrees/y", "git", "rm", "-q", "handlers.txt", env=self.env)
        self.commit("y")
        out = self.land("y", "--check", ok=1)
        self.assertIn("FAIL land/conflict code.txt", out)
        self.assertIn("FAIL land/conflict handlers.txt", out)
        self.assertIn("FAIL land/conflict handlers.txt", self.land("y", "--check", ok=1))
        w = self.on_the_merge("y", commit=False, code_txt="one\nX and Y\nthree\n")
        for _ in range(2):
            self.assertIn("FAIL land/uncommitted", self.land("y", "--check", ok=1))
        self.assertEqual("one\nX and Y\nthree\n", (w / "code.txt").read_text())
        kept = (w / "code.txt").read_text()
        self.on_the_merge("y", code_txt="<<<<<<< HEAD\n" + kept, handlers_txt="one:op1\nx\n")
        out = self.land("y", "--check", ok=1)
        self.assertIn("FAIL land/conflict code.txt", out)
        self.assertNotIn("handlers.txt conflicts", out)
        self.on_the_merge("y", code_txt=kept)
        self.land("y", "--check")

    def test_a_check_worktree_put_back_to_its_head_holds_nothing_typed(self):
        """Its merge is made afresh; while that merge is open, a resolution typed there is refused, one that is live's side whole too."""
        self.passed("x", code_txt="one\nX\nthree\n")
        self.land("x")
        self.change("y")
        self.commit("y", code_txt="one\nY\nthree\n")
        self.land("y", "--check", ok=1)
        for back in (("checkout", "-f"), ("merge", "--abort")):
            w = self.on_the_merge("y", commit=False, code_txt="one\nX\nthree\n")
            self.assertIn("FAIL land/uncommitted", self.land("y", "--check", ok=1))
            sh(w, "git", *back, env=self.env)
            out = self.land("y", "--check", ok=1)
            self.assertIn("FAIL land/conflict code.txt", out)
            self.assertNotIn("land/uncommitted", out)

    def test_what_a_commit_on_the_merge_touches_outside_the_scope_is_taken_back_there(self):
        self.change("y", criteria=[{"id": "scope", "text": "t", "source": "s", "paths": ["a.txt", "BAD"]}])
        self.commit("y", a_txt="1\n", BAD="1\n")
        self.land("y", "--check", ok=1)
        self.on_the_merge("y", b_txt="1\n")
        self.assertIn("b.txt is outside", self.land("y", "--check", ok=1))
        w = self.d / "server/.worktrees/check-y"
        sh(w, "git", "rm", "-qf", "b.txt", env=self.env)
        sh(w, "git", "commit", "-qm", "out", env=self.env)
        self.assertIn("FAIL lint/bad", self.land("y", "--check", ok=1))

    def test_what_upstream_main_brings_is_not_the_changes_and_what_the_change_touches_is(self):
        """The branch starts at an upstream main live has not merged, and live conflicts with a file of it."""
        self.passed("x", code_txt="one\nX\nthree\n")
        self.land("x")
        self.commit("up", up_txt="1\n", more_txt="1\n", code_txt="one\nup\nthree\n")
        self.git("server", "push", "-q", "origin", "dev/up:main")
        self.git("server", "fetch", "-q", "origin")
        self.change("y", criteria=[{"id": "scope", "text": "t", "source": "s", "paths": ["a.txt"]}])
        self.commit("y", a_txt="1\n")
        self.assertIn("FAIL land/conflict code.txt", self.land("y", "--check", ok=1))
        self.on_the_merge("y", code_txt="one\nX and up\nthree\n")
        self.land("y", "--check")
        self.commit("y", up_txt="2\n")   # upstream's file, and now the change's
        out = self.land("y", "--check", ok=1)
        self.assertIn("up.txt is outside", out)
        self.assertNotIn("more.txt is outside", out)
        self.assertNotIn("code.txt is outside", out)

    def upstream_moves(self, repo="server", **files):
        self.commit("up", repo, **files)
        self.git(repo, "push", "-q", "origin", "dev/up:main")
        self.git(repo, "fetch", "-q", "origin")

    def test_a_landing_that_brings_upstream_commits_replays_every_landed_change(self):
        """A branch that starts at an upstream main live has not merged lands beside another: refused by a landed change's scenario."""
        says = lambda text: [{"id": "talk", "text": "t", "source": "s", "on": ["desktop"], "steps": [{"tool": "get_dialogue", "arguments": {}, "expect": {"text": text}}]}]
        played = lambda: (self.d / "played").read_text().count("get_dialogue")
        self.change("old", criteria=says("Dooooom!"))
        self.commit("old", old_txt="1\n")
        self.hd("ready", "old")
        self.land("old")
        start = self.git("server", "merge-base", "origin/main", "fork/staging")
        self.upstream_moves(up_txt="1\n")
        self.change("held", criteria=says("oo"))
        self.assertIn(f"(from {start})", self.hd("show", "held"))
        self.git("server", "worktree", "add", "-q", "-b", "dev/held", ".worktrees/held", start)
        self.commit("held", held_txt="1\n")
        self.hd("ready", "held")
        before = played()
        self.assertNotIn("brings upstream", self.land("held"))
        self.assertEqual(before + 1, played())   # its own alone
        for slug in ("x", "y"):
            self.change(slug, criteria=says("Doo" if slug == "x" else "oom"))
            self.commit(slug, **{f"{slug}_txt": "1\n"})
            self.hd("ready", slug)
        (self.d / "dialogue").write_text("Doom")   # what upstream main breaks: neither x nor y asks it
        live = self.live()
        self.assertIn("old: step 1", self.land("x", "--check", ok=1))
        self.assertIn("old: step 1", self.land("x", "y", ok=1))
        self.assertEqual(live, self.live())
        (self.d / "dialogue").write_text("Dooooom!")
        self.hd("ready", "x")
        before = played()
        self.assertIn("brings upstream", self.land("x"))
        self.assertEqual(before + 3, played())   # old, held and x
        self.hd("ready", "y")
        before = played()
        self.assertNotIn("brings upstream", self.land("y"))   # live holds that commit now
        self.assertEqual(before + 1, played())

    def test_a_package_starts_at_upstream_main_itself(self):
        self.change("x", feature="f")
        self.upstream_moves(up_txt="1\n")
        self.assertIn("(from refs/remotes/origin/main)", self.hd("show", "pr-f-server"))
        self.assertNotIn("(from refs/remotes/origin/main)", self.hd("show", "x"))

    def test_upstream_lands_with_no_run_and_a_revert_reopens_nothing(self):
        self.passed("x", a_txt="1\n")
        self.land("x")
        self.commit("up", up_txt="1\n")
        self.git("server", "push", "-q", "origin", "dev/up:main")
        self.git("server", "fetch", "-q", "origin")
        self.assertIn("--from refs/remotes/origin/main --repo server", self.hd())
        self.hd("define", "server")
        self.hd("define", "server", "--unit", "talk:up", "--kind", "talk", "--source", "wiki Up", "--symbol", "upsym")
        self.change("theirs", criteria=[{"id": "talk", "text": "t", "source": "s", "steps": [{"tool": "get_dialogue", "arguments": {}}]}])
        self.hd("unit", "theirs", "talk:up")
        self.assertIn('Agent(dev, "hd show theirs code")', self.hd())   # neither live nor upstream main names it: it is built
        self.commit("up2", branch="dev/up2", code_txt="one\ntwo\nthree\nupsym\n")
        self.git("server", "push", "-q", "origin", "dev/up2:main")
        self.git("server", "fetch", "-q", "origin")
        self.assertIn("theirs  server P2  runs 0  upstream main already names upsym", self.hd())   # asked of the code: no run builds it again
        self.land("--from", "refs/remotes/origin/main", "--repo", "server")
        self.assertNotIn("--from", self.hd())
        self.assertEqual((self.at_live("a.txt"), self.at_live("up.txt")), ("1", "1"))
        self.hd("close", "x", "not wanted")
        self.land("--revert", "x", "--why", "not wanted")
        with self.assertRaises(AssertionError):
            self.at_live("a.txt")
        self.assertEqual(self.at_live("up.txt"), "1")
        self.assertEqual(self.next("x"), "")

    def test_a_trailer_in_a_dev_commit_claims_nothing(self):
        self.change("ghost")
        self.passed("x", a_txt="1\n")
        w = self.d / "server/.worktrees/x"
        sh(w, "git", "commit", "-q", "--allow-empty", "-m", "sly\n\nChange: ghost", env=self.env)
        self.hd("ready", "x")
        self.judge("x")
        self.land("x")
        self.assertIn("Agent(dev", self.next("ghost"))


class Library(Sandbox):
    """A library's change is live with the server built with it, or not at all."""
    def setUp(self):
        super().setUp()
        self.cfg["drives"].append("library")
        (self.d / "hd.yaml").write_text(json.dumps(self.cfg))

    def lib(self, ref="main"):
        return sh(self.d / "library-fork.git", "git", "rev-parse", ref, env=self.env)

    def test_it_lands_with_the_server_built_with_it_and_a_check_stands(self):
        self.passed("x", "library", a_txt="1\n")
        before = self.lib()
        self.land("x", "--check")
        self.assertEqual((before, "library: none"), (self.lib(), self.at_live("stack.lock")))
        checked = (self.d / "checked").read_text()
        self.assertIn("land.py x", self.next("x"))
        self.land("x")
        self.assertEqual(checked, (self.d / "checked").read_text())   # the same commit, so the same server's tree: nothing is checked twice
        self.assertEqual(f"library: {self.lib()}", self.at_live("stack.lock"))
        self.assertEqual("1", sh(self.d / "library-fork.git", "git", "show", "main:a.txt", env=self.env))
        self.assertEqual(self.live(), (self.d / "running").read_text().strip())
        self.assertEqual("", self.next("x"))

    def test_one_that_brings_upstream_commits_replays_the_servers_landed_changes_again_after_a_kill(self):
        self.change("talk", criteria=[{"id": "talk", "text": "t", "source": "s", "on": ["desktop"], "steps": [{"tool": "get_dialogue", "arguments": {}, "expect": {"text": "Doo"}}]}])
        self.commit("talk", a_txt="1\n")
        self.hd("ready", "talk")
        self.land("talk")
        Land.upstream_moves(self, "library", up_txt="1\n")
        self.passed("x", "library", a_txt="1\n")
        code = KILL.replace('if {when!r} == "after": real(*a, **k)', 'if a[0].key == "library": return real(*a, **k)')
        r = subprocess.run([sys.executable, "-c", code.format(harness=str(ROOT / "harness"), step="push", when="")], env=self.env, capture_output=True, text=True)
        self.assertEqual(-9, r.returncode, r.stdout + r.stderr)
        self.git("library", "fetch", "-q", "fork")
        self.passed("z", z_txt="1\n")
        self.land("z")   # the server's live moved, so its tree with the library is another
        (self.d / "dialogue").write_text("Hello.")
        self.assertIn("talk: step 1", self.land("x", ok=1))
        self.assertEqual("library: none", self.at_live("stack.lock"))
        (self.d / "dialogue").write_text("Doo")
        self.hd("ready", "x")
        self.judge("x")
        self.land("x")
        self.passed("w", "library", w_txt="1\n")
        self.assertNotIn("brings upstream", self.land("w"))   # the lock names that commit now

    def test_the_server_refusing_it_leaves_both_and_is_its_verdict(self):
        self.passed("x", "library", BADSERVER="1\n")
        before = self.lib(), self.live()
        self.assertIn("FAIL build/library", self.land("x", ok=1))
        self.assertEqual(before, (self.lib(), self.live()))
        self.assertIn("failed at", self.next("x"))

    def test_killed_between_the_two_pushes_it_is_landed_again(self):
        self.passed("x", "library", a_txt="1\n")
        code = KILL.replace('if {when!r} == "after": real(*a, **k)', 'if a[0].key == "library": return real(*a, **k)')
        r = subprocess.run([sys.executable, "-c", code.format(harness=str(ROOT / "harness"), step="push", when="")], env=self.env, capture_output=True, text=True)
        self.assertEqual(-9, r.returncode, r.stdout + r.stderr)
        self.assertEqual("library: none", self.at_live("stack.lock"))
        self.git("library", "fetch", "-q", "fork")
        self.assertIn("land.py x", self.next("x"))
        self.land("x")
        self.assertEqual(f"library: {self.lib()}", self.at_live("stack.lock"))
        self.assertEqual("", self.next("x"))


for _step in ("worktree", "merge", "check", "verify", "push", "deploy"):
    for _when in ("before", "after"):
        setattr(Land, f"test_killed_{_when}_{_step}", lambda self, s=_step, w=_when: self.killed(s, w))


if __name__ == "__main__":
    unittest.main()
