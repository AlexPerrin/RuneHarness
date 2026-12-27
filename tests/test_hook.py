"""The hook's JSON in and out: bind, the denials, the scope line, the hand-back."""
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "harness"))
import hook  # noqa: E402
import store  # noqa: E402

STOP_SCOPE = hook.act.stop_scope   # the real one: setUp puts a stand-in in its place


class Hook(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        store.DB = str(Path(self.dir.name) / "hd.db")
        self.db = store.connect()
        self.db.execute("INSERT INTO run(change, role, mode, input, brief, listed_at) VALUES ('h-one', 'dev', 'code', 'i', 'state/briefs/1.md', 't')")
        hook.act.tick_later = lambda: None
        hook.act.stop_scope = lambda r: None

    def tearDown(self):
        self.db.close()
        self.dir.cleanup()

    def test_approve_and_close_denied_to_every_agent(self):
        out = hook.pre_tool_use({"tool_name": "Bash", "tool_input": {"command": "python3 harness/hd.py approve x abc"}})
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")
        self.assertEqual(hook.pre_tool_use({"tool_name": "Bash", "tool_input": {"command": "hd show x"}}), {})

    def test_the_driver_closes_on_the_users_word_and_nobody_else_does(self):
        close = {"tool_name": "Bash", "tool_input": {"command": "python3 harness/hd.py close x why"}}
        from unittest import mock
        for role, agent, denied in (("driver", None, False), ("orchestrator", None, True), ("driver", "a1", True), (None, None, True)):
            with mock.patch.object(hook, "session_role", return_value=role):
                out = hook.pre_tool_use({**close, **({"agent_id": agent} if agent else {})})
                self.assertEqual(bool(out) and out["hookSpecificOutput"].get("permissionDecision") == "deny", denied, (role, agent))
        with mock.patch.object(hook, "session_role", return_value="driver"):
            out = hook.pre_tool_use({"tool_name": "Bash", "tool_input": {"command": "hd.py approve x abc"}})
            self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_approve_or_close_in_a_quoted_argument_is_text_unless_it_runs(self):   # alerts 84, 85
        for cmd in ['grep -n "hd approve <slug>\\|PR rounds" docs/*.md', "hd.py new x --title 'hd close denies text'"]:
            self.assertEqual(hook.pre_tool_use({"tool_name": "Bash", "tool_input": {"command": cmd}}), {})
        for cmd in ['bash -c "hd approve x abc"', "eval 'hd.py close x'"]:
            out = hook.pre_tool_use({"tool_name": "Bash", "tool_input": {"command": cmd}})
            self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_a_heredoc_body_is_data_unless_a_shell_reads_it(self):   # alerts 85, 96
        for cmd in ["cd x && python3 - <<'EOF'\np='harness/hd.py'\ns=s.replace('''hd.py close x\nhd approve y''', '')\nEOF\nhd show x",
                    "cat > f.md <<EOF\nrun hd approve <feature> <head>\nEOF"]:
            self.assertEqual(hook.pre_tool_use({"tool_name": "Bash", "tool_input": {"command": cmd}}), {})
        for cmd in ["bash <<'EOF'\nhd approve x abc\nEOF", "cat <<EOF | sh\nhd.py close x\nEOF", "python3 - <<EOF\nprint(1)\nEOF\nhd close x"]:
            out = hook.pre_tool_use({"tool_name": "Bash", "tool_input": {"command": cmd}})
            self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny", cmd)

    def test_an_agent_whose_run_ended_by_close_or_stop_is_denied_every_tool(self):
        self.db.execute("UPDATE run SET agent_id='ag1', started_at='t', ended_at='t', end_kind='close' WHERE id=1")
        out = hook.pre_tool_use({"tool_name": "Read", "tool_input": {"file_path": "/x"}, "agent_id": "ag1"})
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")
        self.assertIn("run 1 ended: its change was closed", out["hookSpecificOutput"]["permissionDecisionReason"])
        self.assertEqual(hook.subagent_stop({"agent_id": "ag1", "last_assistant_message": "ok", "stop_hook_active": False}), {})

    def test_bind_on_the_brief_then_scope_each_command(self):
        out = hook.pre_tool_use({"tool_name": "Bash", "tool_input": {"command": "ls", "timeout": 5}, "agent_id": "ag1"})
        self.assertEqual(out["hookSpecificOutput"]["updatedInput"], {"command": f"export HD_AGENT=ag1 GIT_CEILING_DIRECTORIES={hook.act.STATE}; ls", "timeout": 5})   # no run's: marked only
        hook.pre_tool_use({"tool_name": "Read", "tool_input": {"file_path": "/x/state/briefs/1.md"}, "agent_id": "ag1"})
        r = self.db.execute("SELECT agent_id, started_at FROM run WHERE id=1").fetchone()
        self.assertEqual(r["agent_id"], "ag1")
        self.assertIsNotNone(r["started_at"])
        out = hook.pre_tool_use({"tool_name": "Bash", "tool_input": {"command": "ls"}, "agent_id": "ag1"})
        self.assertRegex(out["hookSpecificOutput"]["updatedInput"]["command"], r"^export HD_AGENT=ag1 .*hd\.py scope 1; ls$")

    def runs(self):
        """Two runs, each with a mobile and a desktop up, and a third with none, over a state dir of their own."""
        import json
        root = Path(self.dir.name)
        self.addCleanup(setattr, store, "STATE", store.STATE); self.addCleanup(setattr, hook.act, "STATE", hook.act.STATE)
        store.STATE = hook.act.STATE = str(root / "state")
        for i, slug, port, desk in ((2, "x-a", 5996, 7978), (3, "x-b", 5998, 7979), (4, "x-c", None, None)):
            self.db.execute("INSERT INTO run(id, change, role, mode, input, brief, listed_at, started_at, agent_id) VALUES (?,?,'dev','code','i','b','t','t',?)", (i, slug, slug))
            if port:
                (root / "state" / slug).mkdir(parents=True)
                (root / "state" / slug / "serial").write_text(f"emulator-{port}\n")
                (root / "state" / slug / "up.json").write_text(json.dumps({"desktops": f"desktop199:{desk}"}))
        return root

    def call(self, agent, tool="Bash", **ti):
        """(refused, the hook's reason or the command it lets run)"""
        o = hook.pre_tool_use({"tool_name": tool, "tool_input": ti, "agent_id": agent, "cwd": self.dir.name}).get("hookSpecificOutput", {})
        return o.get("permissionDecision") == "deny", o.get("permissionDecisionReason") or o.get("updatedInput", {}).get("command")

    def test_each_run_has_its_own_directory_until_it_ends(self):
        import subprocess
        from unittest import mock
        root = self.runs()
        for agent, i, serial in (("x-a", 2, "emulator-5996"), ("x-b", 3, "emulator-5998"), ("x-c", 4, "none")):
            _, cmd = self.call(agent, command="ls")
            self.assertTrue((root / f"state/runs/{i}").is_dir())   # there when its first command runs
            out = subprocess.run(["bash", "-c", cmd.split("; ")[1] + '; echo "$HD_DIR $ANDROID_SERIAL $WSLENV"'], env={"WSLENV": "X"}, capture_output=True, text=True).stdout
            self.assertEqual(out, f"{root}/state/runs/{i} {serial} ANDROID_SERIAL:X\n")
        with mock.patch.object(subprocess, "run"):
            STOP_SCOPE(2)
        self.assertEqual(sorted(p.name for p in (root / "state/runs").iterdir()), ["3", "4"])

    def test_git_in_a_runs_directory_never_finds_the_checkout(self):   # fault 843: a fixture's git there moved the live checkout
        import subprocess
        root = self.runs()
        git = lambda *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=root, check=True, capture_output=True, text=True).stdout
        git("init", "-q", "-b", "main"); git("commit", "-q", "--allow-empty", "-m", "live"); (root / "harness").mkdir()
        def bash(agent, script):   # the hook's exports without its hd call
            cmd = re.sub(r"python3 \S*hd\.py scope \d+;", "", self.call(agent, command=script)[1])
            return subprocess.run(["bash", "-c", cmd], cwd=root, capture_output=True, text=True)
        was = git("for-each-ref"), git("symbolic-ref", "HEAD")
        for agent in ("x-a", "a-reader"):
            for d in ("2", "2/fix/deep", ""):
                r = bash(agent, f"mkdir -p state/runs/{d} && cd state/runs/{d} && git checkout -q -b b")
                self.assertIn("not a git repository", r.stderr)
        self.assertEqual((git("for-each-ref"), git("symbolic-ref", "HEAD")), was)
        for script, top in (('cd "$HD_DIR" && git init -q s && mkdir s/sub && cd s/sub', root / "state/runs/2/s"), ("cd harness", root)):
            self.assertEqual(bash("x-a", script + " && git rev-parse --show-toplevel").stdout.strip(), str(top.resolve()))

    def test_another_changes_device_is_refused_wherever_it_is_named(self):   # fault 797: a shared helper drove another run's emulator
        root = self.runs()
        for port, desk, refused in ((5998, 7979, ("x-a", "x-c", "a-reader")), (5996, 7978, ("x-b", "x-c"))):
            d = root / f"wield{port}"; d.mkdir()
            (d / "g.py").write_text(f'import os\nos.environ["ANDROID_SERIAL"]="emulator-{port}"\n')
            (d / "nav.py").write_text("import os, g\n")
            (d / "tap.sh").write_text(f"P={port}\n/x/adb.exe -s emulator-$P shell input tap 1 1\n")
            (d / "desk.py").write_text(f'import devtools_bridge as b\nb.post("u", "m", {{"arguments": {{"port": {desk}}}}})\n')
            own = "x-a" if port == 5996 else "x-b"
            for cmd in (f"adb.exe -s emulator-{port} logcat -c", f"adb connect 127.0.0.1:{port + 1}", f"curl http://127.0.0.1:{desk}/mcp", f"python3 {d}/g.py",
                        f"cd {d} && python3 - < g.py", f"cd {d.name}; python3 nav.py", f"S={d}; bash $S/tap.sh", f"python3 {d}/desk.py",
                        f"cat > n.py <<'EOF'\nS='emulator-{port}'\nEOF\npython3 n.py", f'git log "$(adb -s emulator-{port} shell id)"'):
                for agent in refused:
                    no, why = self.call(agent, command=cmd)
                    self.assertTrue(no, (agent, cmd)); self.assertIn("another change's up", why)
                self.assertFalse(self.call(own, command=cmd)[0], (own, cmd))   # its own device
            for tool, arg in (("mcp__osrs-devtools-mobile__click", {"serial": f"emulator-{port}"}), ("mcp__osrs-devtools-desktop__click", {"port": desk})):
                for agent in refused:
                    self.assertTrue(self.call(agent, tool, **arg)[0], (agent, tool))
                self.assertFalse(self.call(own, tool, **arg)[0])

    def test_a_long_chain_of_scripts_is_read_within_the_hooks_timeout(self):   # past it the hook answers nothing: no refusal, no scope
        from unittest import mock
        root = self.runs()

        def lookups(n):
            """The paths looked up for a chain of n scripts, each naming directories of its own; the last one drives x-b's mobile."""
            for i in range(n):
                d = root / f"chain{n}/{i}"; (d / "lib").mkdir(parents=True); (d / "data").mkdir()
                (d / f"s{i}.py").write_text(f'import sys\nsys.path.insert(0, "{d}/lib")\nP = "{d}/data"\n' + "".join(f'"a{i}/b{j}"\n' for j in range(50))
                                            + (f'run("{root}/chain{n}/{i + 1}/s{i + 1}.py")\n' if i < n - 1 else "import far\n"))
            (root / f"chain{n}/0/lib/far.py").write_text('S = "emulator-5998"\n')   # imported by the last, in a directory only the first names
            with mock.patch("os.path.isfile", side_effect=os.path.isfile) as f, mock.patch("os.path.isdir", side_effect=os.path.isdir) as d:
                no, why = self.call("x-a", command=f"python3 {root}/chain{n}/0/s0.py")
            self.assertTrue(no); self.assertIn("far.py", why)
            return f.call_count + d.call_count
        self.assertLess(lookups(40), 5 * lookups(10))   # four times the scripts, about four times the lookups

    def test_a_device_only_mentioned_is_not_driven(self):
        self.runs()
        for cmd in ('hd fault 2 "sent input to emulator-5998"', "grep -rn emulator-5998 evidence | head", 'git commit -m "x\nemulator-5998" f.py',
                    "sed -n 7979,7990p notes.txt", f"python3 -m unittest {Path(hook.__file__).parents[1]}/tests/test_hook.py"):   # the last: a suite whose fixtures name it
            self.assertFalse(self.call("x-a", command=cmd)[0], cmd)
        self.assertTrue(self.call("x-a", command="grep -o emulator-5998 f | xargs -I{} adb -s {} shell id")[0])

    def test_handback_ends_the_run_once_and_blocks_a_missing_line(self):
        self.db.execute("UPDATE run SET agent_id='ag1', started_at='t' WHERE id=1")
        out = hook.subagent_stop({"agent_id": "ag1", "last_assistant_message": "I am done.", "stop_hook_active": False})
        self.assertEqual(out["decision"], "block")
        out = hook.subagent_stop({"agent_id": "ag1", "last_assistant_message": "done\nrun 1: submitted " + "a" * 40, "agent_transcript_path": "/none"})
        self.assertEqual(out, {})
        r = self.db.execute("SELECT * FROM run WHERE id=1").fetchone()
        self.assertEqual((r["end_kind"], r["record"][:18]), ("handback", "run 1: submitted a"))
        self.assertIn('"first_edit": null', r["usage_json"])   # the first-edit measure is recorded at the run's end
        self.assertEqual(hook.subagent_stop({"agent_id": "ag1", "last_assistant_message": "run 1: PASS"}), {})  # already ended

    def test_handback_as_a_tool_call_ends_the_run_and_a_wrong_line_is_denied(self):
        self.db.execute("UPDATE run SET agent_id='ag1', started_at='t' WHERE id=1")
        out = hook.pre_tool_use({"tool_name": "SubagentHandback", "tool_input": {"message": "done, see above"}, "agent_id": "ag1", "transcript_path": "/x/s.jsonl", "session_id": "s"})
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")
        out = hook.pre_tool_use({"tool_name": "SubagentHandback", "tool_input": {"message": "run 1: handoff"}, "agent_id": "ag1", "transcript_path": "/x/s.jsonl", "session_id": "s"})
        self.assertEqual(out, {})
        r = self.db.execute("SELECT end_kind, record FROM run WHERE id=1").fetchone()
        self.assertEqual((r["end_kind"], r["record"]), ("handoff", "run 1: handoff"))

    def test_a_run_waiting_on_a_background_task_is_left_alone(self):
        self.db.execute("UPDATE run SET agent_id='ag1', started_at='t' WHERE id=1")
        out = hook.subagent_stop({"agent_id": "ag1", "last_assistant_message": "waiting for the build", "stop_hook_active": False,
                                  "background_tasks": [{"id": "b1", "type": "bash", "status": "running"}]})
        self.assertEqual(out, {})
        self.assertIsNone(self.db.execute("SELECT ended_at FROM run WHERE id=1").fetchone()[0])

    def test_unbound_agent_binds_by_its_record_line(self):
        out = hook.subagent_stop({"agent_id": "ag9", "last_assistant_message": "run 1: submitted " + "b" * 40, "agent_transcript_path": "/none"})
        self.assertEqual(out, {})
        r = self.db.execute("SELECT agent_id, end_kind FROM run WHERE id=1").fetchone()
        self.assertEqual((r["agent_id"], r["end_kind"]), ("ag9", "handback"))

    def test_a_resumed_session_id_binds_as_the_live_session_of_its_role(self):
        import os
        for mod, name in ((hook.act, "definition_blob"), (hook, "claude_pid")):
            self.addCleanup(setattr, mod, name, getattr(mod, name))
        hook.act.definition_blob = lambda: "d2"
        self.db.execute("INSERT INTO session(pid, pid_start, session_id, definition, started_at, ended_at, end_kind, drain_at, role) "
                        "VALUES (1, 1, 's42', 'd1', 't0', 't1', 'exit', 't0', 'orchestrator')")
        hook.claude_pid = lambda: os.getpid()
        hook.session_start({"session_id": "s42", "agent_type": "orchestrator"})
        rows = self.db.execute("SELECT * FROM session WHERE session_id='s42'").fetchall()
        self.assertEqual(len(rows), 1)
        s = rows[0]
        self.assertEqual((s["pid"], s["role"], s["definition"], s["ended_at"], s["end_kind"], s["drain_at"]),
                         (os.getpid(), "orchestrator", "d2", None, None, None))
        live = self.db.execute("SELECT session_id FROM session WHERE ended_at IS NULL AND pid=? AND role='orchestrator'", (os.getpid(),)).fetchall()
        self.assertEqual([r["session_id"] for r in live], ["s42"])

    def process(self, agent):
        """A live process whose argv carries `--agent <agent>`, standing in for that claude. Returned once it prints its
        line: Popen returns while the exec is still under way, when /proc/<pid>/cmdline can read empty."""
        import subprocess
        p = subprocess.Popen([sys.executable, "-c", "import sys; print('up', flush=True); sys.stdin.read()", "--agent", agent],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.addCleanup(p.wait)
        self.addCleanup(p.stdout.close)
        self.addCleanup(p.stdin.close)
        self.assertEqual(p.stdout.readline(), "up\n")
        return p.pid

    def as_process(self, pid):
        self.addCleanup(setattr, hook, "claude_pid", hook.claude_pid)
        self.addCleanup(setattr, hook.act, "definition_blob", hook.act.definition_blob)
        hook.act.definition_blob = lambda: "d"
        hook.claude_pid = lambda: pid

    def live(self, role):
        return [r["session_id"] for r in self.db.execute("SELECT session_id FROM session WHERE role=? AND ended_at IS NULL ORDER BY id", (role,))]

    def test_the_orchestrator_binds_from_its_process_for_every_source_without_agent_type(self):
        orch = self.process("orchestrator")
        self.as_process(orch)
        for source in ("startup", "resume", "clear", "compact"):   # a fresh session id from each source, no agent_type
            hook.session_start({"session_id": f"o-{source}", "source": source})
            self.assertEqual(self.live("orchestrator"), [f"o-{source}"], source)
            hook.session_end({"session_id": f"o-{source}"})
        hook.session_start({"session_id": "o", "source": "startup"})
        t0 = self.db.execute("SELECT started_at FROM session WHERE session_id='o'").fetchone()["started_at"]
        self.db.execute("UPDATE session SET started_at='t0' WHERE session_id='o'")
        for source in ("compact", "resume"):   # the same process again: its row, its start and its role stay
            hook.session_start({"session_id": "o", "source": source})
            s = self.db.execute("SELECT * FROM session WHERE session_id='o'").fetchone()
            self.assertEqual((s["role"], s["started_at"], s["ended_at"]), ("orchestrator", "t0", None), source)
        self.assertTrue(t0)
        hook.session_start({"session_id": "o2", "source": "clear"})   # /clear: the new id is the orchestrator, the old row ends
        self.assertEqual(self.live("orchestrator"), ["o2"])
        hook.session_start({"session_id": "nested", "source": "startup", "agent_type": "orchestrator"})   # a claude inside it
        self.assertEqual(self.live("orchestrator"), ["o2"])
        self.assertEqual(self.live("driver"), [])

    def test_no_other_session_is_recorded_as_the_orchestrator(self):
        drv = self.process("driver")
        self.as_process(drv)
        for source in ("startup", "resume", "clear", "compact"):
            hook.session_start({"session_id": f"d-{source}", "source": source})
            hook.session_end({"session_id": f"d-{source}"})
        self.assertEqual(self.live("orchestrator"), [])
        self.assertEqual(self.db.execute("SELECT count(*) n FROM session WHERE role='orchestrator'").fetchone()["n"], 0)

    def test_the_orchestrator_row_stays_open_past_every_other_session_end(self):
        orch, drv = self.process("orchestrator"), self.process("driver")
        self.as_process(orch)
        hook.session_start({"session_id": "o", "source": "startup"})
        hook.session_start({"session_id": "nested", "source": "startup"})   # a short-lived claude under the orchestrator
        hook.session_end({"session_id": "nested"})
        hook.claude_pid = lambda: drv
        hook.session_start({"session_id": "d", "source": "startup"})   # the driver, a 7 s child
        hook.session_end({"session_id": "d"})
        hook.session_start({"session_id": "o", "source": "resume"})   # a claude resuming the orchestrator's id elsewhere
        hook.session_end({"session_id": "o"})
        s = self.db.execute("SELECT * FROM session WHERE session_id='o'").fetchone()
        self.assertEqual((s["pid"], s["role"], s["ended_at"]), (orch, "orchestrator", None))
        hook.claude_pid = lambda: orch
        hook.session_end({"session_id": "o"})   # its own exit ends it
        self.assertEqual(self.live("orchestrator"), [])

    def test_a_run_started_under_the_live_orchestrator_survives_its_session_events(self):   # alert 122: runs 633, 639
        import observe
        orch = self.process("orchestrator")
        self.as_process(orch)
        hook.session_start({"session_id": "o", "source": "startup"})
        self.db.execute("UPDATE session SET started_at='2026-01-01T00:00:00+00:00' WHERE session_id='o'")
        self.db.execute("UPDATE run SET agent_id='ag1', started_at='2026-01-01T00:01:00+00:00' WHERE id=1")
        hook.session_start({"session_id": "o", "source": "compact"})
        hook.session_start({"session_id": "o", "source": "resume"})
        hook.session_start({"session_id": "nested", "source": "startup"})
        hook.session_end({"session_id": "nested"})
        observe.runs(self.db)
        self.assertIsNone(self.db.execute("SELECT ended_at FROM run WHERE id=1").fetchone()["ended_at"])
        hook.session_end({"session_id": "o"})
        observe.runs(self.db)   # the orchestrator gone: the run died with it
        self.assertEqual(self.db.execute("SELECT end_kind FROM run WHERE id=1").fetchone()["end_kind"], "console")

    def test_wrong_run_id_is_not_a_record(self):
        self.db.execute("UPDATE run SET agent_id='ag1', started_at='t' WHERE id=1")
        out = hook.subagent_stop({"agent_id": "ag1", "last_assistant_message": "run 2: PASS", "stop_hook_active": True})
        self.assertEqual(out, {})
        self.assertEqual(self.db.execute("SELECT end_kind FROM run WHERE id=1").fetchone()[0], "console")


if __name__ == "__main__":
    unittest.main()
