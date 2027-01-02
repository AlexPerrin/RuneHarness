"""The hook over the JSON Claude Code sends: a run binds to its agent, ends on a line its record backs, and is denied what
is not an agent's to do."""
import json
import os
import re
import subprocess
import sys
import time
import unittest

from tests.sandbox import ROOT, Sandbox, sh


def asked(event, tool):
    """Whether .claude/settings.json has Claude Code run the hook for that tool: a matcher of names alone is a list of them, any other an unanchored pattern."""
    matchers = [m["matcher"] for m in json.loads((ROOT / ".claude/settings.json").read_text())["hooks"][event]]
    return any(re.search(m, tool) if re.search(r"[^\w\s,|-]", m) else tool in re.split(r"\s*[|,]\s*", m) for m in matchers)


class Hook(Sandbox):
    def hook(self, event, agent="a1", **kw):
        if "tool_name" in kw:
            self.assertTrue(asked(event, kw["tool_name"]), f"Claude Code does not ask the hook of {kw['tool_name']}: .claude/settings.json")
        e = {"hook_event_name": event, "session_id": "s", "transcript_path": str(self.d / "t.jsonl"), **({"agent_id": agent} if agent else {}), **kw}
        cmd = [sys.executable, str(ROOT / "harness/hook.py")]
        if not agent:   # a session's own call: its claude is the nearest, whatever session runs these tests
            cmd = ["claude", "-c", "import subprocess, sys; sys.exit(subprocess.run(sys.argv[1:]).returncode)", *cmd]
        r = subprocess.run(cmd, executable=sys.executable, input=json.dumps(e), capture_output=True, text=True, env=self.env)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def bash(self, command, agent="a1"):
        out = self.hook("PreToolUse", agent, tool_name="Bash", tool_input={"command": command})
        return out.get("hookSpecificOutput", {}).get("permissionDecisionReason", "")

    def back(self, line, agent="a1"):
        out = self.hook("PreToolUse", agent, tool_name="SubagentHandback", tool_input={"message": line})
        return out.get("hookSpecificOutput", {}).get("permissionDecisionReason", "")

    def test_a_run_binds_once_and_ends_on_a_backed_line(self):
        self.change("x")
        self.assertEqual(self.bash("python3 harness/hd.py show x code"), "")
        self.assertIn("live x dev code", self.next("x"))
        self.assertIn("already has a live dev run", self.bash("hd show x judge", agent="a2"))
        head = self.commit("x", a_txt="1\n")
        self.assertIn("is not marked", self.back(f"x: ready {head}"))
        self.hd("ready", "x")
        self.assertIn("hand back exactly one line", self.back("all done!"))
        self.assertEqual(self.back(f"x: ready {head}"), "")
        self.assertIn("Agent(qa", self.next("x"))
        self.assertIn("this run has ended", self.bash("ls"))
        self.assertIn(f"dev code: x: ready {head}", self.hd("show", "x"))

    def test_a_changes_folder_is_committed_and_nothing_else_is(self):
        self.change("x", criteria=False)
        self.bash("hd show x code")
        (self.d / "changes/x/criteria.json").write_text('[{"id": "a", "text": "t", "source": "s", "paths": ["a.txt"]}]')
        (self.d / "stray").write_text("someone else's work")
        sh(self.d, "git", "add", "stray", env=self.env)
        self.hd("criteria", "x")
        (self.d / "changes/x/handoff.md").write_text("the criteria are frozen; the code is left")
        self.assertEqual(self.back("x: handoff"), "")
        self.hd("hold", "x", "later")
        self.assertEqual(sh(self.d, "git", "log", "--format=%s", env=self.env).splitlines(), ["x: hold", "x: handoff", "x: criteria", "x: filed"])
        self.assertEqual(sh(self.d, "git", "ls-files", "changes", env=self.env).split(), ["changes/x/change.md", "changes/x/criteria.json", "changes/x/handoff.md"])
        self.assertEqual(sh(self.d, "git", "status", "--porcelain", "changes", "stray", env=self.env), "A  stray\n?? changes/.lock")

    def test_a_run_binds_only_a_change_that_exists_and_starts_no_stack_before_its_criteria(self):
        self.change("x", criteria=False)
        self.assertIn("no change xx", self.bash("hd show xx code"))
        self.assertIn("Agent(dev", self.next("x"))   # the typo bound nothing
        self.bash("hd show x code")
        self.assertIn("with nothing running", self.bash("python3 stack/server.py up x abc"))
        self.assertIn("with nothing running", self.bash("cd /r && python3 stack/mobile.py start x"))
        self.assertEqual(self.bash("python3 stack/verify.py --read x; sed -n 1,9p stack/server.py"), "")
        code, edit = self.d / "server/.worktrees/x/code.txt", lambda f: json.dumps(self.hook("PreToolUse", tool_name="Edit", tool_input={"file_path": str(f)}))
        self.assertIn("no code yet: write criteria.json", edit(code))
        self.assertEqual(edit(self.d / "changes/x/criteria.json"), "{}")
        self.agree("x", [{"id": "a", "text": "t", "source": "s", "paths": ["a.txt"]}])
        self.assertEqual(self.bash("python3 stack/server.py up x abc"), "")
        self.assertEqual(edit(code), "{}")

    def test_a_run_writes_no_frozen_criteria_once_there_is_code(self):
        self.change("x", criteria=[{"id": "a", "text": "t", "source": "s", "paths": ["a.txt"]}])
        self.bash("hd show x code")
        edit = lambda f: json.dumps(self.hook("PreToolUse", tool_name="Edit", tool_input={"file_path": str(f)}))
        c = "changes/x/criteria.json"
        writes = [f"cat > {c} <<'E'\n[]\nE", f"jq . p.json | tee {c}", f"sed -i 's/1|2/3/' {c}", f"cp p.json {self.d}/{c}; ls", f"mv p.json '{c}'",
                  f"python3 - <<'E'\np='{c}'\nd=json.load(open(p))\njson.dump(d, open(p, 'w'), indent=1)\nE", f"python3 - <<'E'\nopen('{c}', \"w\").write(t)\nE", f"python3 -c \"Path('{c}').write_text(t)\""]
        reads = [f"cat {c}", f"cp {c} p.json", f"sed -n 1,5p {c} > p.json", f"python3 - <<'E'\np='{c}'\nd=json.load(open(p))\njson.dump(d, open('p.json', 'w'))\nE", f"git -C {self.d} checkout abc -- {c}", "cat > p.json"]
        for call in (*writes, *reads):
            self.assertEqual(self.bash(call), "", call)
        self.assertEqual(edit(self.d / c), "{}")
        self.commit("x", a_txt="1\n")
        for call in writes:
            self.assertIn("they change by an answer alone", self.bash(call), call)
        for call in reads:
            self.assertEqual(self.bash(call), "", call)
        self.assertIn("they change by an answer alone", edit(self.d / c))
        self.assertEqual(edit(self.d / "p.json"), "{}")

    def test_a_filed_change_ends_the_run_only_when_its_own_waits_for_it(self):
        self.change("x")
        self.bash("hd show x code")
        self.assertIn("nothing waits for it, go on", self.hd("new", "later", "--track", "server", "--title", "t", "--priority", "P3"))
        self.assertIn("x does not wait for later", self.back("x: filed later"))
        self.assertIn("hand back `x: filed first`", self.hd("new", "first", "--track", "server", "--title", "t", "--blocks", "x"))
        self.assertEqual(self.back("x: filed first"), "")

    def test_a_package_that_lacks_code_ends_its_run_on_the_member_it_filed(self):
        self.change("x", feature="feat/x")
        self.commit("x", a_txt="1\n")
        self.hd("ready", "x")
        self.judge("x")
        self.land("x")
        package = "pr-feat-x-server"
        self.bash(f"hd show {package} code")
        self.assertIn("x has landed", self.back(f"{package}: filed x"))
        self.hd("new", "beside", "--track", "server", "--title", "t")
        self.assertIn("does not wait for beside", self.back(f"{package}: filed beside"))
        self.assertIn("--track server", self.hd("new", "lacks", "--track", "client", "--title", "t", "--blocks", package, ok=1))
        self.assertIn("--track server", self.hd("new", "lacks", "--track", "server", "--title", "t", "--feature", "feat/y", "--blocks", package, ok=1))
        self.assertIn(f"hand back `{package}: filed lacks`", self.hd("new", "lacks", "--track", "server", "--title", "t", "--blocks", package))
        self.assertEqual(self.back(f"{package}: filed lacks"), "")
        self.assertIn("members not landed: lacks", self.next(package))

    def test_a_pass_needs_its_verdict(self):
        self.change("x")
        self.commit("x", a_txt="1\n")
        self.hd("ready", "x")
        self.bash("hd show x judge")
        self.assertIn("no such verdict", self.back("x: PASS"))
        self.judge("x")
        self.assertIn("no such verdict", self.back("x: FAIL"))
        self.assertEqual(self.back("x: PASS"), "")

    def test_what_is_not_an_agents_to_do(self):
        self.cfg["repos"]["library"]["live"] = "staging-next"   # a live branch is what hd.yaml says it is
        (self.d / "hd.yaml").write_text(json.dumps(self.cfg))
        for c in ("python3 harness/hd.py approve feat/x abc", "hd close x no", "gh pr create -t x", "gh pr comment 5 -b x", "gh api -X POST repos/a/b/pulls",
                  "gh api repos/a/b/issues/1/comments -f body=x", "git push fork HEAD:staging", "git -C ~/src/OpenRune-Server push origin main", "git push --all fork", "git push fork +dev/x:staging-next",
                  "bash -c 'hd approve feat/x abc'"):
            self.assertNotEqual(self.bash(c), "", c)
        for c in ("git push fork dev/x", "git push fork dev/staging-boots", "gh pr view 5", "gh api repos/a/b/pulls/5", "grep -rn 'hd approve' docs", "git log main", "git commit -m 'push to main'"):
            self.assertEqual(self.bash(c), "", c)
        self.assertEqual(self.bash("python3 harness/hd.py approve feat/x abc", agent=""), "")   # the driver, on the user's word

    def test_another_runs_mobile_and_git_in_the_harness_checkout_are_refused(self):
        self.change("x")
        self.change("y")
        self.bash("python3 harness/hd.py show x code")
        for who, serial in (("x", "emulator-5554"), ("check-x", "emulator-5556"), ("y", "emulator-5558")):
            d = self.d / "state/stack/try" / f"mobile-{who}"
            d.mkdir(parents=True)
            (d / "serial").write_text(serial + "\n")
        for name in ("a.lock", "try.lock", "z.turn", "try/mobile.log"):   # what else lies there
            (self.d / "state/stack" / name).write_text("emulator-5554\n")
        (self.d / "state/stack/try/mobile-gone").mkdir()
        (self.d / "state/stack/try/mobile-gone/serial").symlink_to("removed")   # listed, and not there when it is read
        self.assertEqual(self.bash("adb -s emulator-5554 shell ls; adb -s emulator-5556 logcat -d"), "")
        self.assertIn("emulator-5558 is the mobile of y", self.bash("adb -s emulator-5558 shell ls"))
        for server in json.loads((ROOT / ".mcp.json").read_text())["mcpServers"]:
            self.assertTrue(asked("PreToolUse", f"mcp__{server}__observe"), server)
        self.change("x-two")
        for at, serial in (("y/mobile", 5562), ("x-two/mobile", 5564), ("x-two-b/mobile", 5566), ("x/mobile", 5568), ("x-second/mobile", 5570),
                           ("land-x/mobile", 5572), ("try/mobile-x-control", 5574)):   # started on the server of a change, and as one
            (self.d / "state/stack" / at).mkdir(parents=True)
            (self.d / "state/stack" / at / "serial").write_text(f"emulator-{serial}\n")
        for serial, whose in ((5554, ""), (5556, ""), (5558, "y"), (5562, "y"), (5564, "x-two"), (5566, "x-two"), (5568, ""), (5570, ""), (5572, ""), (5574, "")):
            with self.subTest(serial):
                out = self.hook("PreToolUse", tool_name="mcp__osrs-devtools-mobile__observe", tool_input={"serial": f"emulator-{serial}"})
                said = out.get("hookSpecificOutput", {}).get("permissionDecisionReason", "")
                self.assertIn(f"is the mobile of {whose}, not this run's", said) if whose else self.assertEqual(said, "")
        from tests.sandbox import ROOT as R
        cwd = lambda c, at: self.hook("PreToolUse", tool_name="Bash", tool_input={"command": c}, cwd=str(at)).get("hookSpecificOutput", {}).get("permissionDecisionReason", "")
        self.assertIn("would move the harness's own checkout", cwd("git checkout main", R))
        self.assertEqual([cwd("git status; git log -1", R), cwd("git -C /x/server/.worktrees/x commit -m m", R), cwd("cd /x/w && git commit -m m", R), cwd("git commit -m m", self.d / "server")], ["", "", "", ""])

    def test_nothing_an_agent_runs_reaches_the_users_runelite(self):   # PROBLEM: it is never touched
        top = self.d / "c"
        own = top / "Users/Alex/.runelite"
        (own / "logs").mkdir(parents=True)
        (own / "logs/A.java").write_text("No menu entry matching\n")
        (top / "B.java").write_text("No menu entry matching\n")
        env = {**self.env, "HD_PRIVATE": str(own)}
        apart = lambda c, **more: subprocess.run([str(ROOT / "harness/apart.py"), "bash", "-c", c], cwd=top, capture_output=True, text=True, env={**env, **more})
        # 2026-12-28, hunter-bird-houses: nothing matched, so $D was empty and grep began at /. Here $R stands before it, so that this one begins at the throwaway folder.
        sent = """f=$(grep -rl --include=*.java '"use_item"' RuneHarness src 2>/dev/null | head -5); F=$(echo "$f"|head -1); D=$(dirname $F 2>/dev/null); grep -rn 'No menu entry matching' $R$D/.. --include=*.java | head"""
        for c in (sent, "grep -rl matching .", "cd Users && find .. -type f; ls Alex/.runelite/logs", "python3 -c 'import os; print([f for _, _, f in os.walk(\".\")])'",
                  f"umount {own}; unshare -rm umount {own}; find $R/.."):
            with self.subTest(c):
                r = apart(c, R=f"{top}/Users")   # /Users/.. is the folder's top
                self.assertIn("B.java", r.stdout)
                self.assertNotIn("A.java", r.stdout)
        self.assertEqual(apart("id -u; echo x > new; stat -c %u new; exit 3").stdout.split(), [str(os.getuid())] * 2)   # the user as before, and what they may write
        self.assertEqual(apart("exit 3").returncode, 3)
        self.assertEqual((own / "logs/A.java").read_text(), "No menu entry matching\n")

    def test_a_search_of_the_whole_disk_is_refused(self):
        for c in ("sed -n 1,9p stack/replay.py; find / -path /proc -prune -o -false 2>/dev/null; ls", "A=$(find / -name aapt2 | head -1)", "find /mnt/c/Users/Alex -xdev -size +100M",
                  "grep -rn --include=*.java 'a b' /mnt/c/", "rg x /mnt/c/Users", "ls -lR /mnt", "cd x && du -sh /* 2>/dev/null | sort", "find ~/src / -name x"):
            for agent in ("a1", ""):   # a run's, and a session's own: the user's driver too
                with self.subTest(c, agent=agent):
                    self.assertIn("Search where the thing can be", self.bash(c, agent=agent))
        for c in ("find /home/alex/src ~/.cache -name x", "ls /mnt/c/Users/Alex/AppData/Local/Android/Sdk", "du -sh /mnt/c/osrs-test/run/*", "ls / /mnt/c", "grep -rn ' / ' src", "grep -rn 'find / -name' docs",
                  "grep -v / f", "git commit -m 'no find / here'", "cat > f <<'E'\nfind / -name x\nE", "find src -name x; ls /", "adb shell find / -name x"):
            with self.subTest(c):
                self.assertEqual(self.bash(c), "")
        for tool in ("Grep", "Glob"):
            for path, refused in (("/", True), ("/mnt/c", True), ("/home/alex", False), (None, False)):
                with self.subTest(tool, path=path):
                    given = {"pattern": "/", **({"path": path} if path else {})}
                    self.assertEqual(refused, "deny" in json.dumps(self.hook("PreToolUse", tool_name=tool, tool_input=given)))

    def test_no_agent_works_in_a_session_that_sees_the_users_runelite(self):
        self.change("x")
        self.change("y")
        self.assertEqual(self.bash("hd show x code"), "")
        (self.d / "theirs").mkdir()
        self.env["HD_PRIVATE"] = str(self.d / "theirs")
        self.assertIn("hd restart", self.bash("hd show y code", agent="a2"))
        self.assertIn("hd restart", self.bash("ls", agent="a3"))
        for tool in ("Grep", "Glob"):
            self.assertIn("deny", json.dumps(self.hook("PreToolUse", "a3", tool_name=tool, tool_input={"pattern": "x"})))
        self.assertEqual([self.bash("ls"), self.bash("ls", agent="")], ["", ""])   # a run already bound ends as it began; the session itself can restart

    def test_a_run_writes_scratch_files_in_its_own_folder_alone(self):
        self.change("x")
        self.change("y")
        self.bash("hd show x code")
        self.bash("hd show y code", agent="a2")
        brief = lambda slug: re.search(r"scratchpad: (\S+)", self.hd("show", slug, "code"))[1]
        x, y = brief("x"), brief("y")
        self.assertNotEqual(x, y)
        self.assertTrue(os.path.isdir(x) and os.path.isdir(y))
        shared = "/tmp/claude-1000/s/136730540722/scratchpad"
        for c in (f"cat > {shared}/t.py <<'E'\nx\nE", f"cd {shared} && python3 t.py", f"S={shared}; echo x > $S/msg", f"python3 - <<'E'\nopen('{shared}/e.py', 'w')\nE",
                  "echo x > /tmp/claude-1000/-home-x/0a-1b/scratchpad/x/t.py", f"echo x > {y}/t.py", "echo x > state/scratch/y-2/t.py", "rm -r state/scratch/*"):
            self.assertIn(f"go in {x}", self.bash(c), c)
        for c in (f"echo x > {x}/t.py && python3 {x}/t.py", f"cd {x}; ls", "tail /tmp/claude-1000/-home-x/0a-1b/tasks/b1.output", "grep -rn scratchpad docs"):
            self.assertEqual(self.bash(c), "", c)
        write = lambda path, agent="a1": self.hook("PreToolUse", agent, tool_name="Write", tool_input={"file_path": path, "content": shared})
        self.assertIn(f"go in {x}", write(f"{shared}/t.py")["hookSpecificOutput"]["permissionDecisionReason"])
        self.assertEqual([write(f"{x}/t.py"), write(f"{shared}/t.py", agent="")], [{}, {}])   # the session's scratchpad is the session's own
        self.assertNotIn("scratchpad", self.hd("show", "x"))
        self.assertIn("evidence/x)", self.hd("show", "x", "code"))   # what a later change may read

    def test_a_runs_server_is_named_after_its_change(self):
        self.change("x")
        self.bash("python3 harness/hd.py show x code")
        for name, refused in (("x", False), ("x-second", False), ("mlogin", True), ("xy", True), ("$n", True)):
            with self.subTest(name):
                self.assertEqual(refused, "named after its change" in self.bash(f"python3 stack/server.py up {name} 0123abcd"))

    def test_a_runs_desktop_on_a_server_of_no_run_is_its_changes(self):
        self.change("x")
        self.bash("python3 harness/hd.py show x code")
        for how, refused in (("start x", False), ("start x-second admin", False), ("start live as x for $$", False), ("start live for $$", True), ("start live", True), ("start live admin", True), ("start live as x", False), ("start live admin as x 2>&1 | tail -3", False),
                             ("start live as y", True), ("stop live", True), ("stop live; echo as x", True), ("stop live as x", False), ("start live\necho as x", True), ("again live 7780-k", False)):
            with self.subTest(how):
                self.assertEqual(refused, "admin] as x" in self.bash(f"python3 stack/desktop.py {how}"))

    def test_a_hook_that_fails_refuses_the_call(self):   # Claude Code lets a call through on any other failure than one it is told to block on
        self.change("x")
        self.bash("hd show x code")
        self.env["HD_STATE"] = str(self.d / "hd.yaml" / "state")
        r = subprocess.run([sys.executable, str(ROOT / "harness/hook.py")], input=json.dumps({"hook_event_name": "PreToolUse", "agent_id": "a1", "tool_name": "Bash", "tool_input": {"command": "ls"}}),
                           capture_output=True, text=True, env=self.env)
        self.assertEqual((r.returncode, r.stdout), (1, ""))   # a failure, not an answer
        self.assertIn("NotADirectoryError", r.stderr)
        for entry in json.loads((ROOT / ".claude/settings.json").read_text())["hooks"]["PreToolUse"]:
            self.assertEqual([h.get("onFailure") for h in entry["hooks"]], ["block"] * len(entry["hooks"]))

    def test_an_idle_agent_is_asked_once_then_lost(self):
        self.change("x")
        self.bash("hd show x code")
        t = self.d / "agent-a1.jsonl"
        t.write_text("".join(json.dumps(r) + "\n" for r in (
            {"agentId": "a1", "toolUseResult": "Error: no"}, {"agentId": "a1", "toolUseResult": {"backgroundTaskId": "b1"}}, {"agentId": "a1", "toolUseResult": {"taskId": "m1"}},
            {"agentId": "a1", "toolUseResult": {"isAsync": True, "agentId": "r1"}}, {"agentId": "a1", "toolUseResult": {"stdout": "live y agent a2, its task b9"}})))
        stop = lambda *running, **kw: self.hook("SubagentStop", agent_transcript_path=str(t), last_assistant_message="hm", background_tasks=[{"id": i} for i in running], **kw)
        others = ("a1", "a2", "b9")   # Claude Code lists the session's: the agent that stops, another run, that run's command
        for own in ("b1", "m1", "r1"):
            self.assertEqual(stop(*others, own), {}, own)
        self.assertEqual(stop(*others)["decision"], "block")
        self.assertIn("live x dev", self.next("x"))
        stop(*others, stop_hook_active=True)
        self.assertIn("Agent(dev", self.next("x"))

    def test_a_stopped_run_and_a_dead_session_free_the_change(self):
        self.change("x")
        self.bash("hd show x code")
        self.hd("stop", "x")
        self.assertIn("this run has ended (stop)", self.bash("ls"))
        self.bash("hd show x code", agent="a2")
        import store
        db = store.connect(str(self.d / "state/hd.db"))
        db.execute("UPDATE run SET session_start=1 WHERE agent_id='a2'")   # its session's process is gone
        self.assertIn("Agent(dev", self.next("x"))
        self.assertEqual(self.bash("hd show x code", agent="a3"), "")
        self.assertEqual([r["end_kind"] for r in db.execute("SELECT end_kind FROM run ORDER BY id")], ["stop", "lost", None])
        db.close()

    def test_what_a_run_started_is_being_removed_once_its_end_is_recorded(self):   # REQUIREMENTS H5
        (self.d / "sweep.py").write_text("import sys\nwith open(sys.argv[0] + '.ran', 'a') as f: f.write('ran\\n')\n")
        self.env["HD_SWEEP"], ran = str(self.d / "sweep.py"), self.d / "sweep.py.ran"
        self.change("x")

        def ends(n, how):
            self.bash("hd show x code", agent=f"a{n}")
            self.assertEqual(n - 1, len(ran.read_text().splitlines()) if n > 1 else 0)
            how(f"a{n}")
            end = time.time() + 15
            while not ran.exists() or len(ran.read_text().splitlines()) < n:
                self.assertLess(time.time(), end)
                time.sleep(0.05)
        (self.d / "changes/x/handoff.md").write_text("what is left")
        ends(1, lambda a: self.assertEqual("", self.back("x: handoff", agent=a)))
        (self.d / "t.jsonl").write_text("")
        ends(2, lambda a: self.hook("SubagentStop", a, agent_transcript_path=str(self.d / "t.jsonl"), last_assistant_message="hm", stop_hook_active=True))
        ends(3, lambda a: self.hd("stop", "x"))

    def test_past_the_limit_a_run_is_told_to_hand_off(self):
        self.change("x")
        self.bash("hd show x code")
        t = self.d / "s/subagents"
        t.mkdir(parents=True)
        (t / "agent-a1.jsonl").write_text(json.dumps({"message": {"usage": {"input_tokens": 900, "cache_read_input_tokens": 200}}}) + "\n")
        out = self.hook("PostToolUse", tool_name="Bash", tool_input={"command": "ls"})
        self.assertIn("x: handoff", out["hookSpecificOutput"]["additionalContext"])
        self.assertEqual(self.back("x: handoff"), "")


if __name__ == "__main__":
    unittest.main()
