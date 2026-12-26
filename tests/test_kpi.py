"""kpi.py: a run's tokens and validation calls from its transcript; the machine's steps from the landing's own lines."""
import json
import os
import subprocess
import sys

from tests.sandbox import ROOT, Sandbox

sys.path.insert(0, str(ROOT / "harness"))
import kpi  # noqa: E402


def message(mid, usage, *calls):
    return json.dumps({"message": {"role": "assistant", "id": mid, "usage": usage, "content": [{"type": "tool_use", "name": n, "input": i} for n, i in calls]}})


class Kpi(Sandbox):
    def test_a_transcript_counts_each_message_once_and_names_what_each_call_validates(self):
        t = self.d / "t.jsonl"
        t.write_text("\n".join([
            message("m1", {"input_tokens": 10, "cache_read_input_tokens": 100, "output_tokens": 5}, ("Bash", {"command": "python3 harness/land.py x --check"})),
            message("m1", {"input_tokens": 10, "cache_read_input_tokens": 100, "output_tokens": 5}, ("mcp__osrs-devtools-desktop__get_dialogue", {})),
            message("m2", {"input_tokens": 1, "cache_creation_input_tokens": 8, "output_tokens": 2}, ("Bash", {"command": "cat tracks/fork/track.md; python3 stack/verify.py --read x"}), ("mcp__osrs-mcp__wiki_page", {}), ("Skill", {"skill": "accuracy"})),
            "not json"]))
        got = kpi.transcript(str(t))
        self.assertEqual(got["tokens"], {"input_tokens": 11, "cache_creation_input_tokens": 8, "cache_read_input_tokens": 100, "output_tokens": 7})
        self.assertEqual(got["calls"], {"check": 1, "play": 1, "shell": 1, "source": 1, "skill": 1})
        self.assertEqual(got["prose"], {"tracks/fork/track.md": 1, ".claude/skills/accuracy/SKILL.md": 1})

    def test_a_landing_leaves_its_steps_and_the_report_gives_them_to_the_change(self):
        self.change("x")
        self.commit("x", a_txt="1\n")
        self.land("x", "--check")
        self.land("x", "--check")
        (self.d / "server/.worktrees/x/BAD").write_text("")
        subprocess.run("git add . && git commit -qm bad", shell=True, cwd=self.d / "server/.worktrees/x", env=self.env, check=True)
        self.land("x", "--check", ok=1)
        steps = [json.loads(x) for x in (self.d / "state/steps.jsonl").read_text().splitlines()]
        self.assertEqual([(s["name"], s["step"], s["result"]) for s in steps], [("check-x", "check", "passed"), ("check-x", "check", "cached"), ("check-x", "check", "refused")])
        self.assertEqual(steps[2]["rules"], ["lint/bad"])
        self.hd()
        db = __import__("sqlite3").connect(self.d / "state/hd.db")
        db.execute("INSERT INTO run(change, role, mode, session_pid, session_start, agent_id, transcript, started_at, ended_at) VALUES ('x','dev','code',1,1,'a','','2020-01-01T00:00:00+00:00','2020-01-01T00:10:00+00:00')")
        db.commit()
        out = json.loads(self.run_py("harness/kpi.py", "--json"))
        self.assertEqual(out["changes"]["x"]["failures_found_by"], {"check": 1})
        self.assertEqual(out["changes"]["x"]["machine_runs"], {"check passed": 1, "check cached": 1, "check refused": 1})
        self.assertEqual((out["runs"][0]["minutes"], out["changes"]["x"]["judged"]), (10.0, 1))
