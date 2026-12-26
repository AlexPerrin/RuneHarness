"""The replay criterion (tracks/harness/replay.sh, docs/ARCHITECTURE.md §9): over one snapshot the same candidate and
base give the same answer every time, and the moment's load (a live run) does not change it."""
import shutil
import sqlite3
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures"
RUN = subprocess.run   # bound at import: another suite's test may stand in for subprocess.run while it runs


class Replay(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d)
        repo, live = self.d / "repo", self.d / "live"   # a throwaway harness repo (the base) and the live checkout
        (repo / "harness").mkdir(parents=True)
        for f in (ROOT / "harness").glob("*.py"):
            shutil.copy(f, repo / "harness")
        shutil.copy(ROOT / "hd.yaml", repo)
        git = lambda *a: RUN(["git", "-C", str(repo), *a], check=True, capture_output=True, text=True).stdout.strip()
        git("init", "-q"); git("add", "-A")
        git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "base")
        self.base = git("rev-parse", "HEAD")
        self.repo = repo
        self.cand = self.d / "cand"   # the candidate's files: the base with one changed reason text
        shutil.copytree(repo, self.cand, ignore=shutil.ignore_patterns(".git"))
        p = self.cand / "harness" / "decide.py"
        p.write_text(p.read_text().replace('DONE = Step("done", "done")', 'DONE = Step("done", "done and landed")'))
        shutil.copytree(FIXTURE / "defs-1", live / "harness")
        (live / "state").mkdir()
        self.db = live / "state" / "hd.db"
        shutil.copy(FIXTURE / "ledger-1.db", self.db)
        self.live = live

    def snapshot(self):   # the ledger as it is, WAL included
        sqlite3.connect(self.db).backup(sqlite3.connect(self.d / "raw.db"))

    def replay(self, slug="h-none"):
        env = {"PATH": "/usr/bin:/bin", "HOME": str(self.d), "HD_DB": str(self.db), "HD_ROOT": str(self.live),
               "HD_REPO": str(self.repo), "HD_TCOMMIT": self.base, "HD_BASE": self.base, "HD_SLUG": slug}
        r = RUN(["bash", str(ROOT / "tracks" / "harness" / "replay.sh")], cwd=self.cand, env=env, capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def test_the_replay_twice_on_one_snapshot_gives_the_same_answer(self):
        first, second = self.replay(), self.replay()
        self.assertEqual(first, second)
        self.assertEqual(first[0], 1)
        self.assertIn("+h-probe                      done: done and landed", first[1])   # the gate log shows the diff of the plans
        self.assertIn("-h-probe                      done: done", first[1])

    def test_a_live_run_in_the_snapshot_does_not_change_the_replay(self):  # the moment's load is brought to rest first
        (self.live / "harness" / "changes" / "h-live.md").write_text("---\nslug: h-live\ntrack: harness\npriority: P1\n---\n# an open change\n\nbody\n")
        tick = lambda: RUN(["python3", "harness/hd.py", "tick", "--dry-run", "--offline", "--db", str(self.d / "raw.db"),
                                       "--defs", str(self.live / "harness")], cwd=self.repo, capture_output=True, text=True).stdout
        self.snapshot()
        before, raw = self.replay(), tick()
        with sqlite3.connect(self.db) as db:
            db.execute("INSERT INTO run(change, role, mode, input, brief, listed_at, started_at) VALUES ('h-live','qa','criteria','x','b','t','t')")
        self.snapshot()
        self.assertNotEqual(tick(), raw)   # over the snapshot as it is, the live run turns h-live's step into a wait
        self.assertEqual(self.replay(), before)

    def test_replay_md_explains_the_difference(self):
        (self.live / "evidence" / "h-none").mkdir(parents=True)
        (self.live / "evidence" / "h-none" / "replay.md").write_text("the done reason names the landing\n")
        rc, out = self.replay()
        self.assertEqual(rc, 0)
        self.assertIn("as explained in evidence/h-none/replay.md", out)


class SubmitAfterReplay(unittest.TestCase):  # G5: a head failed by the replay comes back explained or changed
    def setUp(self):
        import sys
        sys.path.insert(0, str(ROOT / "harness"))
        import hd
        import store
        self.hd, self.store = hd, store
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d)
        self.saved = store.DB, store.ROOT, hd.change, hd.track, hd.make_candidate, hd.act.git, hd.act.is_ancestor, hd.act.tick_later
        def restore():
            store.DB, store.ROOT, hd.change, hd.track, hd.make_candidate, hd.act.git, hd.act.is_ancestor, hd.act.tick_later = self.saved
        self.addCleanup(restore)
        store.DB, store.ROOT = str(self.d / "hd.db"), str(self.d)
        from decide import Change, Track
        hd.change = lambda slug: Change(slug, "harness")
        hd.track = lambda ch, cfg=None: Track("harness", "r", str(self.d), "refs/heads/main")
        hd.act.git = lambda path, *a, check=True, env=None: "c" * 40
        hd.act.is_ancestor = lambda *a: False
        hd.act.tick_later = lambda: None
        self.made = []
        hd.make_candidate = lambda db, cfg, ch, T, head, cmd: self.made.append(head) or ("t" * 40, "d" * 40, None, "b" * 40)
        db = self.db = store.connect()
        db.execute("INSERT INTO submission(change, head, tree, tcommit, at) VALUES ('h-x', ?, ?, ?, 't')", ("c" * 40, "t" * 40, "d" * 40))
        db.execute("INSERT INTO criterion(change, rid, kind, text, cmd, source, created_at) VALUES ('h-x', 'replay', 'script', 'r', 'bash tracks/harness/replay.sh', 'seed', 't')")
        db.execute("INSERT INTO check_result(criterion_id, tree, ok, note, at) VALUES (1, ?, 0, 'replay: the candidate plans differently', 't')", ("t" * 40,))

    def submit(self):
        import argparse
        self.hd.cmd_submit(argparse.Namespace(slug="h-x"))

    def test_the_same_head_after_a_replay_failure_is_refused_until_replay_md_explains_it(self):
        with self.assertRaises(SystemExit) as e:
            self.submit()
        self.assertIn("failed the replay", str(e.exception.code))
        self.assertEqual(self.made, [])   # refused before any candidate
        (self.d / "evidence" / "h-x").mkdir(parents=True)
        (self.d / "evidence" / "h-x" / "replay.md").write_text("why it differs\n")
        self.submit()
        self.assertEqual(self.made, ["c" * 40])

    def test_a_head_whose_replay_passed_is_not_refused_by_the_replay(self):
        self.db.execute("UPDATE check_result SET ok=1, note=NULL")
        self.assertEqual(self.store.replay_unexplained(self.db, "h-x", "c" * 40), "")
        self.assertEqual(self.store.replay_unexplained(self.db, "h-x", "e" * 40), "")   # a changed head: never submitted


if __name__ == "__main__":
    unittest.main()
