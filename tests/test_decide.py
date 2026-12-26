"""decide.plan over a hand-built ledger: one class per PRD group it touches."""
import json
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "harness"))
import decide  # noqa: E402
import store  # noqa: E402
from decide import Cfg, Change, Goal, Track  # noqa: E402

T = Track("harness", "AlexPerrin/osrs-harness", "/nowhere", "refs/heads/v9", "", "harness", {"gate": "harness-1", "ship": "harness-1"})
F = Track("fork", "AlexPerrin/OpenRune-Server", "/nowhere", "refs/remotes/origin/main", "OpenRune/OpenRune-Server", "dev",
          {"build": "fork-1", "gate": "fork-1", "deploy": "fork-1"}, "fork")
CFG = Cfg(agents=2, hold="P2", tracks={"harness": T, "fork": F})
TIP, TREE, TC = "a" * 40, "b" * 40, "c" * 40


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.db = store.connect(str(Path(self.dir.name) / "hd.db"))
        self.L = store.Ledger(self.db)
        self.ch = Change("h-one", "harness", priority="P2")

    def tearDown(self):
        self.db.close()
        self.dir.cleanup()

    def step(self, ch=None):
        return {a.change: a.step for a in decide.plan(self.L, [ch or self.ch], CFG)}[(ch or self.ch).slug]

    def submit(self):
        self.db.execute("INSERT INTO ref(repo, name, sha) VALUES ('harness', 'refs/heads/harness/h-one', ?)", (TIP,))
        self.db.execute("INSERT INTO submission(change, head, tree, tcommit, at) VALUES ('h-one', ?, ?, ?, 't1')", (TIP, TREE, TC))

    def agreed(self, slug="h-one", at="t"):   # the change's criteria from its definition, agreed before its code
        self.db.execute("INSERT INTO run(change, role, mode, input, brief, listed_at, ended_at, end_kind, record) VALUES (?,'qa','criteria','c','b',?,?,'handback','run 0: criteria agreed')", (slug, at, at))

    def run_row(self, input, **kw):
        cols = {**dict(change="h-one", role="dev", mode="code", input=input, brief="b", listed_at="t"), **kw}
        self.db.execute(f"INSERT INTO run({','.join(cols)}) VALUES ({','.join('?' * len(cols))})", tuple(cols.values()))


class Tempo(Base):  # T1, T3, T4
    def test_new_change_lists_one_dev_run_until_a_run_exists_with_that_input(self):
        self.agreed()
        s = self.step()
        self.assertEqual((s.kind, s.role, s.mode, s.why), ("run", "dev", "code", "new"))
        self.run_row(s.input, ended_at="t", end_kind="stop")
        self.assertEqual(self.step().kind, "wait")

    def test_a_run_stopped_once_started_gets_a_successor(self):   # a wedged run did not do the work; a withdrawn listing above stays parked
        s = self.step()
        self.run_row(s.input, started_at="t", ended_at="t", end_kind="stop")
        self.assertEqual(self.step().kind, "run")

    def test_a_live_run_blocks_the_change(self):
        self.run_row("x")
        self.assertIn("run 1 dev", self.step().why)

    def test_successor_after_console_death_or_handoff(self):   # for every run kind: the rule is the plan's, not a guard's
        s = self.step()
        self.run_row(s.input, ended_at="t", end_kind="handoff")
        self.assertEqual(self.step().kind, "run")
        self.run_row(s.input, ended_at="t", end_kind="console", role="qa", mode="criteria")
        self.assertEqual(self.step().kind, "run")
        self.run_row(s.input, ended_at="t", end_kind="handback", record="run 3: submitted x")
        self.assertIn("ended (handback) with this input", self.step().why)

    def test_a_dep_landing_after_a_failed_verdict_rejudges_the_same_head_once(self):   # the failure was the dep's: a dev can only resubmit it
        ch = Change("h-one", "harness", priority="P2", deps=["h-dep"])
        self.submit()
        self.run_row("i1", ended_at="t", end_kind="stop"); self.run_row("i2", ended_at="t", end_kind="stop")
        d = store.digest([])
        self.db.execute("INSERT INTO verdict(change, head, run, ok, criteria_digest, at, built) VALUES ('h-one', ?, 1, 0, ?, 't2', ?)", (TIP, d, TREE))
        C = mock.Mock(L=self.L)
        v = self.L.last_verdict("h-one", TIP)
        self.assertFalse(decide.outdated(C, ch, v))
        self.db.execute("INSERT INTO landed(change, target, sha, at) VALUES ('h-dep', 'refs/heads/v9', 's', 't3')")
        self.assertTrue(decide.outdated(C, ch, v))
        self.db.execute("INSERT INTO verdict(change, head, run, ok, criteria_digest, at, built) VALUES ('h-one', ?, 2, 0, ?, 't4', ?)", (TIP, d, TREE))
        self.assertFalse(decide.outdated(C, ch, self.L.last_verdict("h-one", TIP)))   # judged again and failed: a dev's now

    def test_a_failed_verdict_waits_for_a_dep_submitted_since(self):   # alert 111: dep resubmitted, not in the judged candidate
        ch, dep = Change("h-one", "harness", deps=("h-dep",)), Change("h-dep", "harness")
        self.submit()
        self.run_row("j1", role="qa", mode="judge", ended_at="t", end_kind="handback")
        self.db.execute("INSERT INTO verdict(change, head, run, ok, criteria_digest, at, built) VALUES ('h-one', ?, 1, 0, ?, 't2', ?)", (TIP, store.digest([]), TREE))
        C = decide.Ctx(self.L, CFG, {"h-one": ch, "h-dep": dep})
        self.assertEqual(decide.dev_due(C, ch).role, "dev")   # no dep moved: the head's
        self.db.execute("INSERT INTO submission(change, head, tree, tcommit, at) VALUES ('h-dep', 'd1', 'dt', 'dc', 't2')")
        s = decide.dev_due(C, ch)
        self.assertEqual(s.kind, "wait", s.why)
        self.assertIn("dep h-dep submitted since", s.why)
        self.db.execute("INSERT INTO criterion(change, rid, kind, text, source, created_at) VALUES ('h-one', 'x', 'script', 't', 'seed', 't3')")
        self.assertEqual(decide.dev_due(C, ch).role, "dev")   # another reason too: the dev runs
        self.db.execute("DELETE FROM criterion")
        self.db.execute("INSERT INTO landed(change, target, sha, at) VALUES ('h-dep', 'refs/heads/v9', 's', 't3')")
        self.assertIsNone(decide.dev_due(C, ch))   # landed: outdated, judge_due re-judges

    def test_a_dep_landing_remakes_the_candidate_before_the_judge(self):   # alert 115: the re-judge ran on a candidate without the landed dep
        ch, dep = Change("h-one", "harness", deps=("h-dep",)), Change("h-dep", "harness")
        C = decide.Ctx(self.L, CFG, {"h-one": ch, "h-dep": dep})
        self.submit()
        self.run_row("j1", role="qa", mode="judge", ended_at="t", end_kind="handback")
        self.db.execute("INSERT INTO criterion(change, rid, kind, text, source, created_at) VALUES ('h-one', 'acc', 'judge', 't', 'seed', 't0')")
        self.db.execute("INSERT INTO job(kind, key, ok, ended_at) VALUES ('gate', ?, 1, 't')", (f"{TREE}:harness-1",))
        self.db.execute("INSERT INTO verdict(change, head, run, ok, criteria_digest, at, built) VALUES ('h-one', ?, 1, 0, ?, 't2', ?)",
                        (TIP, decide.judged_digest(C, ch), TREE))
        self.db.execute("INSERT INTO landed(change, target, sha, at) VALUES ('h-dep', 'refs/heads/v9', 's', 't3')")
        s = decide.next(C, ch)
        self.assertEqual((s.kind, s.key), ("remake", TIP), s.why)
        self.db.execute("INSERT INTO event(at, kind, change, detail) VALUES ('t4', 'remade', 'h-one', 'unchanged')")
        s = decide.next(C, ch)
        self.assertEqual((s.role, s.mode), ("qa", "judge"), s.why)   # the same tree: re-judged as before
        self.db.execute("INSERT INTO landed(change, target, sha, at) VALUES ('h-dep', 'live', 's', 't5')")
        self.assertEqual(decide.next(C, ch).kind, "remake")   # a later landing: made again
        self.db.execute("INSERT INTO event(at, kind, change, detail) VALUES ('t6', 'candidate-conflict', 'h-one', ?)", (TIP[:7] + " conflicts in a",))
        s = decide.next(C, ch)
        self.assertEqual((s.role, s.mode), ("dev", "code"), s.why)   # the head no longer merges: its dev's
        self.assertIn("candidate conflict: conflicts in a", s.why)

    def test_a_waiver_after_a_failed_verdict_rejudges_the_same_head_not_a_dev(self):   # fork-presence-push-not-delivered: acc-4 waived, the dev could only resubmit
        self.submit()
        for rid in ("acc-4", "done-stack"):
            self.db.execute("INSERT INTO criterion(change, rid, kind, text, source, created_at) VALUES ('h-one', ?, 'judge', 't', 'seed', 't0')", (rid,))
        d = decide.digest([(c["rid"], c["text"]) for c in self.L.criteria("h-one", "judge")])
        self.run_row("j1", role="qa", mode="judge", ended_at="t", end_kind="handback")
        self.db.execute("INSERT INTO job(kind, key, ok, ended_at) VALUES ('gate', ?, 1, 't')", (f"{TREE}:harness-1",))
        self.db.execute("INSERT INTO verdict(change, head, run, ok, criteria_digest, at, built) VALUES ('h-one', ?, 1, 0, ?, 't2', ?)", (TIP, d, TREE))
        self.assertEqual(self.step().role, "dev")
        self.db.execute("UPDATE criterion SET waived=1 WHERE rid='acc-4'")
        s = self.step()
        self.assertEqual((s.role, s.mode), ("qa", "judge"))

    def test_the_same_head_submitted_after_a_failed_verdict_rejudges_it_once(self):   # fork-revision-243: acc-9 failed on an unpublished rsprot tag; the dev published it (track.sh rsprot) and submitted 5ef24a3 again
        self.db.execute("INSERT INTO ref(repo, name, sha) VALUES ('harness', 'refs/heads/harness/h-one', ?)", (TIP,))
        self.db.execute("INSERT INTO criterion(change, rid, kind, text, source, created_at) VALUES ('h-one', 'acc-9', 'judge', 't', 'seed', '2026-01-01T00:00:00')")
        self.db.execute("INSERT INTO submission(change, head, tree, tcommit, at) VALUES ('h-one', ?, ?, ?, '2026-01-01T00:00:01')", (TIP, TREE, TC))
        d = decide.digest([(c["rid"], c["text"]) for c in self.L.criteria("h-one", "judge")])
        self.db.execute("INSERT INTO job(kind, key, ok, ended_at) VALUES ('gate', ?, 1, 't')", (f"{TREE}:harness-1",))
        self.run_row("j1", role="qa", mode="judge", ended_at="t2", end_kind="handback")
        self.db.execute("INSERT INTO verdict(change, head, run, ok, criteria_digest, at, built) VALUES ('h-one', ?, 1, 0, ?, '2026-01-01T00:00:02', ?)", (TIP, d, TREE))
        s = self.step()
        self.assertEqual((s.role, s.mode), ("dev", "code"), s.why)   # the FAIL is the dev's
        self.run_row(s.input, started_at="t3", ended_at="t4", end_kind="handback", record=f"run 2: submitted {TIP}")
        self.assertIn("ended (handback) with this input", self.step().why)   # before: parked, nothing to re-judge
        store.submit(self.db, "h-one", TIP, TREE, TC, None, 2)   # hd submit of the same head: the environment fix's record
        s = self.step()
        self.assertEqual((s.kind, s.role, s.mode), ("run", "qa", "judge"), s.why)
        self.run_row(s.input, started_at="t5", ended_at="t6", end_kind="handback", role="qa", mode="judge")
        self.db.execute("INSERT INTO verdict(change, head, run, ok, criteria_digest, at, built) VALUES ('h-one', ?, 3, 0, ?, '9999-01-01T00:00:00', ?)", (TIP, d, TREE))
        s = self.step()
        self.assertEqual((s.role, s.mode), ("dev", "code"), s.why)   # judged again and failed with nothing since: the dev's, no third judge
        self.assertIn("(run 3)", s.why)
        self.db.execute("INSERT INTO verdict(change, head, run, ok, criteria_digest, at, built) VALUES ('h-one', ?, 3, 1, ?, '0', ?)", (TIP, d, TREE))
        self.assertFalse(decide.outdated(mock.Mock(L=self.L), self.ch, self.L.last_verdict("h-one", TIP)))   # a PASS is never stale by a submission

    def test_a_checked_library_change_stages_on_its_own_and_its_staging_moves_the_deploy(self):   # central-game-session: no fork dependent, never live
        C = Track("central", "x/c", "/nowhere", "refs/remotes/origin/main", "Up/c", "dev", {"build": "c-1", "gate": "c-1"}, "fork")
        cfg = Cfg(agents=2, tracks={"harness": T, "fork": F, "central": C})
        lib = Change("c-fix", "central"); ch = Change("s-one", "fork", deps=("c-fix",))
        self.db.execute("INSERT INTO ref(repo, name, sha) VALUES ('central', 'refs/remotes/fork/dev/c-fix', 'h1')")
        self.db.execute("INSERT INTO ref(repo, name, sha, tree) VALUES ('fork', 'refs/heads/staging', 's1', 'tr1')")
        self.db.execute("INSERT INTO submission(change, head, tree, tcommit, at) VALUES ('c-fix', 'h1', 't1', 'h1', 't')")
        for k in ("build", "gate"):
            self.db.execute("INSERT INTO job(kind, key, ok, ended_at) VALUES (?, 't1:c-1', 1, 't')", (k,))
        self.db.execute("INSERT INTO run(change, role, mode, input, brief, listed_at, ended_at) VALUES ('c-fix', 'qa', 'judge', 'i', 'b', 't', 't')")
        self.db.execute("INSERT INTO run(change, role, mode, input, brief, listed_at, ended_at, end_kind, record) VALUES ('c-fix', 'qa', 'criteria', 'c', 'b', 't', 't', 'handback', 'run 2: criteria agreed')")
        self.db.execute("INSERT INTO verdict(change, head, run, ok, criteria_digest, at, built) VALUES ('c-fix', 'h1', 1, 1, 'd', 't', 't1')")
        steps = {a.change: a.step for a in decide.plan(self.L, [ch, lib], cfg)}
        self.assertEqual((steps["c-fix"].kind, steps["c-fix"].key), ("merge", "staging:h1"))   # gate and verdict passed: it joins central's staging
        self.assertNotIn("dep c-fix", steps["s-one"].why)      # its fork dependent builds it in, not held by it
        self.assertEqual(steps["fork:staging"].key, "tr1:fork-1")
        self.db.execute("INSERT INTO landed(change, target, sha, at) VALUES ('c-fix', 'refs/heads/staging', 'cs1', 't2')")
        self.db.execute("INSERT INTO ref(repo, name, sha, tree) VALUES ('central', 'refs/heads/staging', 'cs1', ?)", ("e" * 40,))
        steps = {a.change: a.step for a in decide.plan(self.L, [ch, lib], cfg)}
        self.assertEqual(steps["c-fix"].why, "not yet live on the test server")
        self.db.execute("INSERT INTO landed(change, target, sha, at) VALUES ('c-fix', 'live', 'tr', 't2')")
        steps = {a.change: a.step for a in decide.plan(self.L, [ch, lib], cfg)}
        self.assertEqual(steps["c-fix"].kind, "done")           # a change is done on staging and live
        self.assertEqual(steps["fork:staging"].key, f"tr1_c{'e' * 12}:fork-1")   # the next deploy carries it

    def test_a_client_changes_server_dep_must_be_live_on_the_test_server(self):   # the mobile reaches only the live stack
        cfg = Cfg(agents=2, tracks={"fork": F, "client": Track("client", "x/c", "/nowhere", "refs/remotes/origin/main", "", "client", {"gate": "client-1"}, "origin")})
        srv = Change("s-fix", "fork"); ch = Change("c-one", "client", deps=("s-fix",))
        self.db.execute("INSERT INTO submission(change, head, tree, tcommit, at) VALUES ('s-fix', 'h1', 't1', 'h1', 't')")
        self.db.execute("INSERT INTO landed(change, target, sha, at) VALUES ('s-fix', 'refs/heads/staging', 's1', 't2')")
        self.assertEqual({a.change: a.step for a in decide.plan(self.L, [ch, srv], cfg)}["c-one"].why, "dep s-fix not live on the test server")
        self.db.execute("INSERT INTO landed(change, target, sha, at) VALUES ('s-fix', 'live', 'tr', 't2')")
        self.assertEqual({a.change: a.step for a in decide.plan(self.L, [ch, srv], cfg)}["c-one"].kind, "run")

    def test_a_harness_changes_library_dep_must_be_live(self):   # h-live-sign-in-needs-central: done with central-game-session only submitted
        cen = Track("central", "x/c", "/nowhere", "refs/remotes/origin/main", "Up/c", "dev", {"build": "c-1", "gate": "c-1"}, "fork")
        C = decide.Ctx(self.L, Cfg(agents=2, tracks={"harness": T, "central": cen}), {})
        lib, ch = Change("c-op", "central"), Change("h-one", "harness", deps=("c-op",))
        C.defs.update({c.slug: c for c in (lib, ch)})
        self.db.execute("INSERT INTO submission(change, head, tree, tcommit, at) VALUES ('c-op', 'h1', 't1', 'h1', 't')")
        self.assertEqual(decide.deps_live(C, ch).why, "dep c-op not live on the test server")
        self.db.execute("INSERT INTO landed(change, target, sha, at) VALUES ('c-op', 'live', 'tr', 't2')")
        self.assertIsNone(decide.deps_live(C, ch))

    def test_a_client_change_waits_for_its_server_deps_own_deps_live(self):   # run 185: its dep ran live without the dep's dep
        cfg = Cfg(agents=2, tracks={"fork": F, "client": Track("client", "x/c", "/nowhere", "refs/remotes/origin/main", "", "client", {"gate": "client-1"}, "origin")})
        base = Change("s-base", "fork"); srv = Change("s-fix", "fork", deps=("s-base",))
        ch = Change("c-one", "client", deps=("s-fix",))
        self.db.execute("INSERT INTO landed(change, target, sha, at) VALUES ('s-fix', 'live', 'tr', 't2')")
        step = lambda: {a.change: a.step for a in decide.plan(self.L, [ch, srv, base], cfg)}["c-one"]
        self.assertEqual(step().why, "dep s-base not live on the test server")
        self.db.execute("INSERT INTO landed(change, target, sha, at) VALUES ('s-base', 'live', 'tr', 't2')")
        s1 = step()
        self.assertEqual(s1.kind, "run")
        self.db.execute("DELETE FROM landed WHERE change='s-base'")
        self.assertNotEqual(decide.dev_due(decide.Ctx(self.L, cfg, {c.slug: c for c in (ch, srv, base)}), ch).input, s1.input)   # the dep's dep landing re-runs a parked dev

    def test_a_candidate_carries_its_same_track_deps_transitively(self):   # question 10: central-game-session lacked its dep's dep
        defs = {c.slug: c for c in (Change("c-fix", "central"), Change("c-op", "central", deps=("c-fix", "h-x")),
                                    Change("h-x", "harness"), Change("c-one", "central", deps=("c-op",)))}
        self.assertEqual(decide.candidate_deps(defs.get, defs["c-one"]), ["c-fix", "h-x", "c-op"])

    def test_a_server_fix_live_frees_its_dependents_while_its_pr_holds(self):   # h-mobile-login-page-9 sat behind card 10 and a maintainer
        srv, ch = Change("s-fix", "fork"), Change("h-one", "harness", deps=("s-fix",))
        nxt = Change("s-next", "fork", deps=("s-fix",))
        cfg = Cfg(agents=2, tracks={"harness": T, "fork": F})
        C = decide.Ctx(self.L, cfg, {c.slug: c for c in (srv, ch, nxt)})
        self.db.execute("INSERT INTO landed(change, target, sha, at) VALUES ('s-fix', 'refs/heads/staging', 's1', 't2')")
        self.assertEqual(decide.deps_live(C, ch).why, "dep s-fix not live on the test server")
        self.db.execute("INSERT INTO landed(change, target, sha, at) VALUES ('s-fix', 'live', 'tr', 't2')")
        self.assertIsNone(decide.deps_live(C, ch))

    def test_a_same_track_dep_whose_head_failed_its_gate_holds_its_dependent(self):   # run 270: h-reference-deployment ran on h-ref-server-bundle's failed head
        dep, ch = Change("h-dep", "harness"), Change("h-one", "harness", deps=("h-dep",))
        C = decide.Ctx(self.L, CFG, {c.slug: c for c in (dep, ch)})
        self.db.execute("INSERT INTO ref(repo, name, sha) VALUES ('harness', 'refs/heads/harness/h-dep', 'd1')")
        self.db.execute("INSERT INTO submission(change, head, tree, tcommit, at) VALUES ('h-dep', 'd1', 'td1', 'cd', 't')")
        self.assertIsNone(decide.deps_live(C, ch))   # submitted, gate not run: it joins the candidate
        self.db.execute("INSERT INTO job(kind, key, ok, detail, ended_at) VALUES ('gate', 'td1:harness-1', 0, 'tests', 't')")
        self.assertEqual(decide.deps_live(C, ch).why, "dep h-dep gate failed at d1")
        self.assertEqual({a.change: a.step for a in decide.plan(self.L, [ch, dep], CFG)}["h-one"].kind, "wait")
        self.db.execute("UPDATE ref SET sha='d2' WHERE name='refs/heads/harness/h-dep'")
        self.db.execute("INSERT INTO submission(change, head, tree, tcommit, at) VALUES ('h-dep', 'd2', 'td2', 'cd2', 't2')")
        self.assertIsNone(decide.deps_live(C, ch))   # resubmitted: the new head joins again

    def test_a_dep_on_another_track_waits_for_its_landing_not_its_submission(self):
        dep = Change("h-fix", "harness")
        ch = Change("c-one", "client", deps=("h-fix",))
        cfg = Cfg(agents=2, tracks={"harness": T, "client": Track("client", "x/c", "/nowhere", "refs/remotes/origin/main", "", "client", {"gate": "client-1"}, "origin")})
        self.db.execute("INSERT INTO submission(change, head, tree, tcommit, at) VALUES ('h-fix', 'd1', 'td', 'cd', 't')")
        s = {a.change: a.step for a in decide.plan(self.L, [ch, dep], cfg)}["c-one"]
        self.assertEqual((s.kind, s.why), ("wait", "dep h-fix (harness) not landed"))
        self.db.execute("INSERT INTO landed(change, target, sha, at) VALUES ('h-fix', 'refs/heads/v9', 'd1', 't2')")
        self.assertEqual({a.change: a.step for a in decide.plan(self.L, [ch, dep], cfg)}["c-one"].kind, "run")

    def test_a_dep_landing_is_a_new_input_for_the_dev(self):   # a dev that filed its blocker runs again once the blocker lands
        dep = Change("h-dep", "harness")
        ch = Change("h-one", "harness", deps=("h-dep",))
        self.agreed(); self.agreed("h-dep")
        self.db.execute("INSERT INTO submission(change, head, tree, tcommit, at) VALUES ('h-dep', 'd1', 'td', 'cd', 't')")
        s1 = {a.change: a.step for a in decide.plan(self.L, [ch, dep], CFG)}["h-one"]
        self.run_row(s1.input, ended_at="t", end_kind="handback", record="run 1: filed h-dep")
        self.assertIn("ended (handback)", {a.change: a.step for a in decide.plan(self.L, [ch, dep], CFG)}["h-one"].why)
        self.db.execute("INSERT INTO landed(change, target, sha, at) VALUES ('h-dep', 'refs/heads/v9', 'd1', 't2')")
        s2 = {a.change: a.step for a in decide.plan(self.L, [ch, dep], CFG)}["h-one"]
        self.assertEqual(s2.kind, "run"); self.assertNotEqual(s1.input, s2.input)

    def test_an_appended_section_is_a_new_input_for_the_dev(self):   # the user's word added with hd new --on reaches a parked hand-back
        self.agreed(at="1")
        s1 = self.step()
        self.run_row(s1.input, ended_at="t", end_kind="handback", record="run 1: ask")
        self.assertIn("ended (handback)", self.step().why)
        store.event(self.db, "new", "h-one", None, "appended: Build the tables and land")
        s2 = self.step()
        self.assertEqual((s2.kind, s2.mode), ("run", "criteria"))   # the section's criteria first
        self.agreed(at="u")   # after the event's clock time
        s3 = self.step()
        self.assertEqual((s3.kind, s3.mode), ("run", "code")); self.assertNotEqual(s1.input, s3.input)

    def test_criteria_from_the_definition_before_code_on_every_track(self):   # client-reverse-archive-243: a client change had only its track's seeds
        for ch in (self.ch, Change("c-one", "client")):
            s = decide.plan(self.L, [ch], Cfg(agents=2, hold="P2", tracks={"harness": T, "client": T}))[0].step
            self.assertEqual((s.kind, s.role, s.mode, s.why), ("run", "qa", "criteria", "criteria before code"), ch.slug)
        self.submit()
        self.assertEqual(self.step().kind, "gate")   # code that predates criteria runs, and no section since it: none asked for

    def test_a_section_appended_after_the_submission_reopens_the_change(self):   # 6fccc87 shipped past 8 sections added during its run
        self.agreed(); self.submit()
        self.db.execute("INSERT INTO job(kind, key, ok, ended_at) VALUES ('gate', ?, 1, 't')", (f"{TREE}:harness-1",))
        self.assertEqual(self.step().kind, "ship")
        self.db.execute("INSERT INTO event(at, kind, change, detail) VALUES ('t2', 'new', 'h-one', 'appended: The generator')")
        s = self.step()
        self.assertEqual((s.kind, s.mode, s.why), ("run", "criteria", "criteria: 1 section(s) appended"))   # not the ship
        self.db.execute("INSERT INTO landed(change, target, sha, at) VALUES ('h-one', 'refs/heads/v9', ?, 't3')", (TC,))
        self.assertEqual(self.step().mode, "criteria")   # landed before its section: reopened, not done
        self.agreed(at="t4")
        self.db.execute("INSERT INTO criterion(change, rid, kind, text, source, created_at) VALUES ('h-one', 'generator', 'judge', 'g', 'user', 't4')")
        s = self.step()
        self.assertEqual((s.role, s.mode), ("dev", "code"))
        self.assertIn("criteria added since the submission; section appended since the submission", s.why)
        dep = Change("c-two", "client", deps=("h-one",))
        cfg = Cfg(agents=2, hold="P2", tracks={"harness": T, "client": T})
        self.assertNotIn("not landed", {a.change: a.step for a in decide.plan(self.L, [self.ch, dep], cfg)}["c-two"].why)   # what landed is there to build on
        self.db.execute("UPDATE submission SET at='t5'")   # the dev's head for the section
        self.db.execute("UPDATE landed SET at='t6'")
        self.assertIs(self.step(), decide.DONE)

    def test_agent_count_and_held_band(self):
        other = [Change(f"h-{i}", "harness") for i in range(3)]
        actions = decide.plan(self.L, other, CFG)
        self.assertEqual([a.step.kind for a in actions], ["run", "run", "wait"])
        held = Change("c-x", "client", priority="P3")
        cfg = Cfg(agents=2, hold="P2", tracks={"harness": T, "client": T})
        self.assertEqual(decide.plan(self.L, [held], cfg), [])
        self.assertEqual(decide.priority(Change("h-x", "harness", priority="P3"), {}), "P1")
        self.assertEqual(decide.priority(Change("a", "client", priority="P3"), {"a": [Change("b", "client", priority="P0")]}), "P0")

    def test_a_listing_its_change_no_longer_plans_is_withdrawn(self):   # T4: run 338 held a slot after its change gained a dep
        a, b = Change("h-a", "harness"), Change("h-b", "harness")
        run = decide.plan(self.L, [a], CFG)[0].step
        self.db.execute("INSERT INTO run(change, role, mode, input, brief, listed_at) VALUES ('h-a', ?, ?, ?, 'b', 't')", (run.role, run.mode, run.input))
        self.assertIn("listed", decide.plan(self.L, [a], CFG)[0].step.why)   # still planned: it waits for its spawn
        a = Change("h-a", "harness", deps=("h-b",))   # a dep filed after the listing
        steps = [x.step for x in decide.plan(self.L, [a, b], Cfg(agents=1, tracks={"harness": T}))]
        self.assertEqual([x.kind for x in steps], ["withdraw", "run"])   # its slot goes to the dep's run
        self.db.execute("UPDATE run SET ended_at='t2', end_kind='withdrawn' WHERE change='h-a'")
        self.assertIsNone(decide.parked(self.L, "h-a", run.input))   # a withdrawal parks nothing: the same input is listed again


class Gate(Base):  # G2, G3, H2
    def test_submission_gates_the_candidate_once(self):
        self.submit()
        s = self.step()
        self.assertEqual((s.kind, s.key), ("gate", f"{TREE}:harness-1"))
        self.db.execute("INSERT INTO job(kind, key, pid, pid_start, started_at) VALUES ('gate', ?, 1, 1, 't')", (s.key,))
        self.assertEqual(self.step().kind, "wait")

    def fail(self, kind, k, detail):
        self.db.execute("INSERT INTO job(kind, key, ok, detail, ended_at) VALUES (?, ?, 0, ?, 't')", (kind, k, detail))

    def test_a_failure_runs_once_more_at_the_same_head_and_only_its_repeat_lists_the_dev(self):   # a failure outside the head never reaches a dev
        self.submit()
        k = f"{TREE}:harness-1"
        self.fail("gate", k, "tests (BUILD FAILED in 7s); ci (401 Bad credentials)")
        s = self.step()
        self.assertEqual((s.kind, s.key), ("rerun", f"gate {k}"))
        store.rerun(self.db, "h-one", "gate", k, "tests (BUILD FAILED in 7s); ci (401 Bad credentials)")
        self.assertEqual(self.step().kind, "gate")   # the same key gates again
        self.fail("gate", k, "ci (401 Bad credentials); tests (BUILD FAILED in 9s)")   # the same criteria fail: the head's
        s = self.step()
        self.assertEqual((s.kind, s.role), ("run", "dev"))
        self.assertIn("gate failed twice: ", s.why)

    def test_a_failed_gate_is_read_without_the_criteria_waived_since(self):   # fork-friend-add-updates-list: ci waived, a dev listed on its failure
        self.agreed()
        self.submit()
        k = f"{TREE}:harness-1"
        for rid in ("tests", "ci", "ci-2"):
            self.db.execute("INSERT INTO criterion(change, rid, kind, text, source, created_at) VALUES ('h-one', ?, 'script', 't', 'seed', 't')", (rid,))
        waive = lambda rid: self.db.execute("UPDATE criterion SET waived=1 WHERE rid=?", (rid,))
        gate = lambda detail: self.db.execute("INSERT INTO job(kind, key, change, ok, detail, ended_at) VALUES ('gate', ?, 'h-one', 0, ?, 't')", (k, detail))
        both = "tests (FAILED (errors=1)); ci (conflict: a.toml; b (x) c)"   # a note holding the separator
        gate(both)
        store.rerun(self.db, "h-one", "gate", k, both)
        gate(both)
        waive("ci-2")   # it did not fail: nothing changes
        self.assertEqual(self.step().why, f"gate failed twice: {both}")
        waive("ci")   # the other failure is still the head's: a dev, no alert
        s = self.step()
        self.assertEqual((s.kind, s.role, s.why), ("run", "dev", "gate failed twice: tests (FAILED (errors=1))"))
        waive("tests")
        self.assertEqual(self.step().kind, "ship")   # passed without them, not gated again
        self.db.execute("DELETE FROM job")
        self.db.execute("UPDATE criterion SET waived=0 WHERE rid='ci-2'")
        gate("ci-2 (red)")   # all that failed first is waived: this is a first failure
        self.assertEqual(self.step().kind, "rerun")
        self.db.execute("DELETE FROM job")
        gate("no disk")   # names no criterion: a waiver does not clear it
        self.assertEqual(self.step().kind, "rerun")

    def test_a_second_failure_unlike_the_first_raises_an_alert_and_no_dev(self):
        self.submit()
        k = f"{TREE}:harness-1"
        self.fail("gate", k, "ci (remote: error)")
        store.rerun(self.db, "h-one", "gate", k, "ci (remote: error)")
        self.fail("gate", k, "tests (FAILED (errors=1))")
        s = self.step()
        self.assertEqual((s.kind, s.key), ("alert", f"gate:{k}"))
        self.db.execute("DELETE FROM job"); self.db.execute("INSERT INTO job(kind, key, ok, ended_at) VALUES ('gate', ?, 1, 't')", (k,))
        self.fail("ship", f"refs/heads/v9:{TC}", "gate failed on the merge with the live tip")   # a ship too runs once more first
        self.assertEqual(self.step().kind, "rerun")

    def test_a_fail_verdict_with_its_question_open_lists_no_dev(self):   # the rows only a waiver or a dep clears: qa asks before its verdict
        self.submit()
        self.db.execute("INSERT INTO job(kind, key, ok, ended_at) VALUES ('gate', ?, 1, 't')", (f"{TREE}:harness-1",))
        self.run_row("j", role="qa", mode="judge", ended_at="t2", end_kind="handback")
        self.db.execute("INSERT INTO verdict(change, head, run, ok, criteria_digest, at, built) VALUES ('h-one', ?, 1, 0, ?, 't2', ?)", (TIP, store.digest([]), TREE))
        self.assertEqual(self.step().role, "dev")
        self.db.execute("INSERT INTO ask(change, text, options_json, at) VALUES ('h-one', 'waive done-stack?', '[]', 't2')")
        self.assertIn("question", self.step().why)

    def test_three_starts_without_result_park_the_job(self):
        self.submit()
        for _ in range(3):
            self.db.execute("INSERT INTO attempt(kind, key, cause, at) VALUES ('gate', ?, 'oom', 't1')", (f"{TREE}:harness-1",))
        self.assertIn("3 starts", self.step().why)
        self.db.execute("INSERT INTO job(kind, key, ok, ended_at) VALUES ('ship', 'refs/heads/v9:fix', 1, 't2')")   # a harness fix shipped
        self.assertEqual(self.step().kind, "gate")

    def test_criteria_added_after_submission_list_the_dev(self):
        self.submit()
        self.db.execute("INSERT INTO criterion(change, rid, kind, text, source, created_at) VALUES ('h-one', 'x', 'judge', 't', 'user', 't2')")
        self.assertIn("criteria added", self.step().why)
        self.db.execute("INSERT INTO landed(change, target, sha, at) VALUES ('h-one', 'refs/heads/v9', 'd', 't2')")
        self.assertEqual(self.step().kind, "done")   # landed is done, whatever is seeded later


class Hands(Base):  # H6
    def test_gated_change_ships_then_waits_for_landed(self):
        self.submit()
        self.db.execute("INSERT INTO job(kind, key, ok, ended_at) VALUES ('gate', ?, 1, 't')", (f"{TREE}:harness-1",))
        s = self.step()
        self.assertEqual((s.kind, s.key), ("ship", f"refs/heads/v9:{TC}"))
        self.db.execute("INSERT INTO job(kind, key, ok, ended_at) VALUES ('ship', ?, 1, 't')", (s.key,))
        self.assertIn("not yet landed", self.step().why)
        self.db.execute("INSERT INTO landed(change, target, sha, at) VALUES ('h-one', 'refs/heads/v9', 'd', 't2')")
        self.assertEqual(self.step().kind, "done")

    def test_a_ship_waits_for_every_same_track_dep_in_its_candidate(self):   # 78fdd8a carried an unjudged dep and its FAILed dep to main
        a, b, c = Change("h-one", "harness", deps=("h-b",)), Change("h-b", "harness", deps=("h-c",)), Change("h-c", "harness")
        plan = lambda: {x.change: x.step for x in decide.plan(self.L, [a, b, c], CFG)}["h-one"]
        land = lambda slug: self.db.execute("INSERT INTO landed(change, target, sha, at) VALUES (?, 'refs/heads/v9', 's', 't1')", (slug,))
        self.submit()
        self.db.execute("INSERT INTO job(kind, key, ok, ended_at) VALUES ('gate', ?, 1, 't')", (f"{TREE}:harness-1",))
        self.run_row("j", role="qa", mode="judge", ended_at="t", end_kind="handback")
        self.db.execute("INSERT INTO criterion(change, rid, kind, text, source, created_at) VALUES ('h-one', 'x', 'judge', 't', 'user', 't0')")
        self.db.execute("INSERT INTO verdict(change, head, run, ok, criteria_digest, at, built) VALUES ('h-one', ?, 1, 1, ?, 't2', ?)",
                        (TIP, decide.judged_digest(decide.Ctx(self.L, CFG, {}), a), TREE))
        for slug in ("h-b", "h-c"):
            self.db.execute("INSERT INTO submission(change, head, tree, tcommit, at) VALUES (?, ?, 't', 'c', 't0')", (slug, slug))
        self.assertEqual((plan().kind, plan().why), ("wait", "dep h-c not landed on refs/heads/v9"))
        self.db.execute("INSERT INTO verdict(change, head, run, ok, criteria_digest, at) VALUES ('h-c', 'h-c', 1, 0, 'd', 't1')")
        self.assertEqual(plan().why, "dep h-c not landed on refs/heads/v9")   # a FAIL verdict
        land("h-b")
        self.assertEqual(plan().why, "dep h-c not landed on refs/heads/v9")   # two deps down alone
        land("h-c")
        self.assertEqual(plan().kind, "ship")
        self.db.execute("DELETE FROM landed WHERE change='h-b'")
        self.assertEqual((plan().kind, plan().why), ("wait", "dep h-b not landed on refs/heads/v9"))   # the direct dep alone
        self.db.execute("INSERT INTO change_state(slug, closed_at) VALUES ('h-b', 't')")
        self.assertEqual(plan().kind, "ship")   # closed

    def test_one_ship_per_branch(self):
        self.submit()
        self.db.execute("INSERT INTO job(kind, key, ok, ended_at) VALUES ('gate', ?, 1, 't')", (f"{TREE}:harness-1",))
        self.db.execute("INSERT INTO job(kind, key, pid, pid_start, started_at) VALUES ('ship', 'refs/heads/v9:other', 1, 1, 't')")
        self.assertIn("ship of this branch is running", self.step().why)


class Server(Base):  # G1, H4: criteria before code, the staging merge, one deploy per staging tree
    def setUp(self):
        super().setUp()
        self.ch = Change("genie", "fork")

    def submit(self):
        self.db.execute("INSERT INTO ref(repo, name, sha) VALUES ('fork', 'refs/remotes/fork/dev/genie', ?)", (TIP,))
        self.db.execute("INSERT INTO submission(change, head, tree, tcommit, at) VALUES ('genie', ?, ?, ?, 't1')", (TIP, TREE, TC))

    def test_the_same_head_after_a_failed_gate_is_gated_again(self):  # G5: replay.md written after the gate, then resubmitted
        self.submit()
        self.db.execute("INSERT INTO job(kind, key, ok, detail, ended_at) VALUES ('gate', ?, 0, 'replay', 't')", (f"{TREE}_c0d5265571d90:fork-1",))   # T with a composite suffix
        self.assertTrue(store.regate_failed(self.db, TREE))
        self.assertIsNone(self.db.execute("SELECT 1 FROM job WHERE kind='gate'").fetchone())   # no result: gate_due runs it again
        self.db.execute("INSERT INTO job(kind, key, ok, ended_at) VALUES ('gate', ?, 1, 't')", (f"{TREE}:fork-1",))
        self.assertFalse(store.regate_failed(self.db, TREE))   # a passed gate stays

    def test_a_new_head_of_the_same_candidate_tree_is_gated_again(self):  # G4, fault 395: the gate tests the PR (the head on base) too
        self.db.execute("INSERT INTO run(change, role, mode, input, brief, listed_at, ended_at, end_kind, record) VALUES ('genie','qa','criteria','x','b','t','t','handback','run 1: criteria agreed')")
        self.db.execute("INSERT INTO ref(repo, name, sha) VALUES ('fork', 'refs/remotes/fork/dev/genie', 'bbbbbbb2')")
        for head, ht in ((TIP, "1" * 40), ("bbbbbbb2", "2" * 40)):
            self.db.execute("INSERT INTO submission(change, head, tree, tcommit, at, head_tree) VALUES ('genie', ?, ?, ?, 't1', ?)", (head, TREE, TC, ht))
        self.db.execute("INSERT INTO job(kind, key, ok, ended_at) VALUES ('build', ?, 1, 't')", (f"{TREE}:fork-1",))
        self.db.execute("INSERT INTO job(kind, key, ok, detail, ended_at) VALUES ('gate', ?, 0, 'ci', 't')", (f"{TREE}_h{'1' * 12}:fork-1",))
        s = self.step()
        self.assertEqual((s.kind, s.key), ("gate", f"{TREE}_h{'2' * 12}:fork-1"))   # not the first head's failed gate, and no rebuild

    def test_a_newer_head_is_merged_into_staging_again(self):  # M1, H4: a landed row older than the last submission is void
        self.submit()
        self.db.execute("INSERT INTO landed(change, target, sha, at) VALUES ('genie', 'refs/heads/staging', 's', 't2')")
        self.assertTrue(self.L.landed("genie", "refs/heads/staging"))
        self.db.execute("INSERT INTO submission(change, head, tree, tcommit, at) VALUES ('genie', 'newer', 'tn', 'cn', 't3')")
        self.assertIsNone(self.L.landed("genie", "refs/heads/staging"))

    def test_criteria_run_first_then_dev_then_build_gate_judge_merge_live(self):
        s = self.step()
        self.assertEqual((s.kind, s.role, s.mode), ("run", "qa", "criteria"))
        self.db.execute("INSERT INTO run(change, role, mode, input, brief, listed_at, ended_at, end_kind, record) VALUES ('genie','qa','criteria','x','b','t','t','handback','run 1: criteria agreed')")
        self.assertEqual((self.step().kind, self.step().role), ("run", "dev"))
        self.submit()
        self.assertEqual(self.step().kind, "build")
        self.db.execute("INSERT INTO job(kind, key, ok, ended_at) VALUES ('build', ?, 1, 't')", (f"{TREE}:fork-1",))
        self.assertEqual(self.step().kind, "gate")
        self.db.execute("INSERT INTO job(kind, key, ok, ended_at) VALUES ('gate', ?, 1, 't')", (f"{TREE}:fork-1",))
        self.db.execute("INSERT INTO criterion(change, rid, kind, text, source, created_at) VALUES ('genie', 'acc-1', 'judge', 'r', 'seed', 't0')")
        s = self.step()
        self.assertEqual((s.kind, s.mode), ("run", "judge"))
        d = store.digest([("acc-1", "r")])
        self.db.execute("INSERT INTO run(change, role, mode, input, brief, listed_at, ended_at, end_kind) VALUES ('genie','qa','judge','j','b','t','t','handback')")
        self.db.execute("INSERT INTO verdict(change, head, run, ok, criteria_digest, at, built) VALUES ('genie', ?, 2, 1, ?, 't', ?)", (TIP, d, TREE))
        s = self.step()
        self.assertEqual((s.kind, s.key), ("merge", f"staging:{TIP}"))
        self.db.execute("INSERT INTO landed(change, target, sha, at) VALUES ('genie', 'refs/heads/staging', 's', 't2')")
        self.assertEqual(self.step().why, "not yet live on the test server")   # no texts, no card: a change is our work
        self.db.execute("INSERT INTO landed(change, target, sha, at) VALUES ('genie', 'live', 'tr', 't2')")
        self.assertEqual(self.step().kind, "done")

    def test_a_judge_runs_only_on_a_candidate_of_the_current_staging(self):   # alert 140: run 787 judged a candidate of seven weeks before
        self.agreed("genie")
        self.submit()
        for k in ("build", "gate"):
            self.db.execute("INSERT INTO job(kind, key, ok, ended_at) VALUES (?, ?, 1, 't')", (k, f"{TREE}:fork-1"))
        self.db.execute("INSERT INTO criterion(change, rid, kind, text, source, created_at) VALUES ('genie', 'acc-1', 'judge', 'r', 'seed', 't0')")
        self.db.execute("INSERT INTO ref(repo, name, sha) VALUES ('fork', 'refs/heads/staging', 's1')")
        self.assertEqual((self.step().kind, self.step().key), ("remake", TIP))   # recorded before submission.base: made again once
        self.db.execute("UPDATE submission SET base='s1'")
        self.assertEqual(self.step().mode, "judge")
        self.db.execute("UPDATE ref SET sha='s2' WHERE name='refs/heads/staging'")
        self.assertEqual(self.step().kind, "remake")
        self.db.execute("DELETE FROM job")
        self.assertEqual(self.step().kind, "remake")   # before its build: none of a tree no judge will see
        for k in ("build", "gate"):
            self.db.execute("INSERT INTO job(kind, key, ok, ended_at) VALUES (?, ?, 1, 't')", (k, f"{TREE}:fork-1"))
        self.db.execute("INSERT INTO run(change, role, mode, input, brief, listed_at, ended_at, end_kind) VALUES ('genie','qa','judge','j','b','t','t','handback')")
        self.db.execute("INSERT INTO verdict(change, head, run, ok, criteria_digest, at, built) VALUES ('genie', ?, 2, 1, ?, 't2', ?)", (TIP, store.digest([("acc-1", "r")]), TREE))
        self.assertEqual(self.step().kind, "merge")   # a verdict that stands: no staging move takes it back
        self.db.execute("DELETE FROM verdict")
        self.db.execute("INSERT INTO event(at, kind, change, detail) VALUES ('t3', 'candidate-conflict', 'genie', ?)", (TIP[:7] + " conflicts in a",))
        self.assertEqual((self.step().role, self.step().mode), ("dev", "code"))   # the head no longer merges: no judge

    def test_a_head_merges_into_staging_after_its_deps(self):   # staging runs the head, not the candidate that carried the dep
        dep = Change("base", "fork")
        self.ch = Change("genie", "fork", deps=("base",))
        self.db.execute("INSERT INTO run(change, role, mode, input, brief, listed_at, ended_at, end_kind, record) VALUES ('genie','qa','criteria','x','b','t','t','handback','run 1: criteria agreed')")
        self.submit()
        for k in ("build", "gate"):
            self.db.execute("INSERT INTO job(kind, key, ok, ended_at) VALUES (?, ?, 1, 't')", (k, f"{TREE}:fork-1"))
        self.db.execute("INSERT INTO submission(change, head, tree, tcommit, at) VALUES ('base', 'd1', 'td', 'd1', 't')")
        step = lambda: {a.change: a.step for a in decide.plan(self.L, [self.ch, dep], CFG)}["genie"]
        self.assertEqual(step().why, "dep base not yet on staging")
        self.db.execute("INSERT INTO landed(change, target, sha, at) VALUES ('base', 'refs/heads/staging', 's', 't2')")
        self.assertEqual(step().kind, "remake")   # the candidate again on the staging that now holds the dep
        self.db.execute("INSERT INTO event(at, kind, change, detail) VALUES ('t3', 'remade', 'genie', 'unchanged')")
        self.assertEqual(step().kind, "merge")

    def test_a_composite_candidate_is_keyed_by_the_library_tree_too(self):
        self.db.execute("INSERT INTO run(change, role, mode, input, brief, listed_at, ended_at, end_kind, record) VALUES ('genie','qa','criteria','x','b','t','t','handback','run 1: criteria agreed')")
        self.db.execute("INSERT INTO ref(repo, name, sha) VALUES ('fork', 'refs/remotes/fork/dev/genie', ?)", (TIP,))
        self.db.execute("INSERT INTO submission(change, head, tree, tcommit, composite_json, at) VALUES ('genie', ?, ?, ?, ?, 't1')",
                        (TIP, TREE, TC, json.dumps({"central": {"head": "h", "tree": "c" * 40}})))
        self.assertEqual(self.step().key, f"{TREE}_c{'c' * 12}:fork-1")

    def test_a_resubmission_with_a_moved_composite_is_judged_again(self):   # submissions 202, 203: Central 97698f7 → 9352e48 under one head
        self.db.execute("INSERT INTO run(change, role, mode, input, brief, listed_at, ended_at, end_kind, record) VALUES ('genie','qa','criteria','x','b','t','t','handback','run 1: criteria agreed')")
        self.db.execute("INSERT INTO ref(repo, name, sha) VALUES ('fork', 'refs/remotes/fork/dev/genie', ?)", (TIP,))
        self.db.execute("INSERT INTO criterion(change, rid, kind, text, source, created_at) VALUES ('genie', 'acc-1', 'judge', 'r', 'seed', '0')")
        d = store.digest([("acc-1", "r")])
        old, new = ({"central": {"head": h, "tree": t * 40, "deps": []}} for h, t in (("97698f7", "a"), ("9352e48", "4")))
        self.db.execute("INSERT INTO submission(change, head, tree, tcommit, composite_json, at) VALUES ('genie', ?, ?, ?, ?, 't1')", (TIP, TREE, TC, json.dumps(old)))
        T0 = decide.built(self.L.submission("genie", TIP))
        for k in ("build", "gate"):
            self.db.execute("INSERT INTO job(kind, key, ok, ended_at) VALUES (?, ?, 1, 't')", (k, f"{T0}:fork-1"))
        self.db.execute("INSERT INTO check_result(criterion_id, tree, ok, at) VALUES (1, ?, 0, 't')", (T0,))
        self.db.execute("INSERT INTO run(change, role, mode, input, brief, listed_at, ended_at, end_kind) VALUES ('genie','qa','judge','j','b','t','t','handback')")
        self.db.execute("INSERT INTO verdict(change, head, run, ok, criteria_digest, at, built) VALUES ('genie', ?, 2, 0, ?, 't2', ?)", (TIP, d, T0))
        self.assertIn("verdict FAIL", self.step().why)   # judged at this composite: the dev's
        store.submit(self.db, "genie", TIP, TREE, TC, json.dumps(new), None)   # the same head, Central moved under it
        T1 = decide.built(self.L.submission("genie", TIP))
        for k in ("build", "gate"):
            self.db.execute("INSERT INTO job(kind, key, ok, ended_at) VALUES (?, ?, 1, 't')", (k, f"{T1}:fork-1"))
        s = self.step()
        self.assertEqual((s.kind, s.role, s.mode), ("run", "qa", "judge"), s.why)   # not 'verdict FAIL' with no run
        self.assertEqual(self.L.check_results(T1), {})   # the gate's results at the old composite are not this one's

    def test_merge_conflict_lists_the_dev(self):
        self.db.execute("INSERT INTO run(change, role, mode, input, brief, listed_at, ended_at, end_kind, record) VALUES ('genie','qa','criteria','x','b','t','t','handback','run 1: criteria agreed')")
        self.submit()
        self.db.execute("INSERT INTO ref(repo, name, sha) VALUES ('fork', 'refs/heads/staging', 'aaaaaaa1')")
        self.db.execute("INSERT INTO event(at, kind, change, detail) VALUES ('t', 'merge-conflict', 'genie', ?)", (TIP[:7] + " aaaaaaa content/x.kt",))
        self.assertIn("merge conflict", self.step().why)

    def test_a_conflict_is_merged_again_once_staging_moves(self):   # alert 45: a reverted pin let the head merge
        self.db.execute("INSERT INTO run(change, role, mode, input, brief, listed_at, ended_at, end_kind, record) VALUES ('genie','qa','criteria','x','b','t','t','handback','run 1: criteria agreed')")
        self.submit()
        self.db.execute("INSERT INTO ref(repo, name, sha) VALUES ('fork', 'refs/heads/staging', 'bbbbbbb2')")
        self.db.execute("INSERT INTO event(at, kind, change, detail) VALUES ('t', 'merge-conflict', 'genie', ?)", (TIP[:7] + " aaaaaaa content/x.kt",))
        self.assertNotEqual(self.step().role, "dev")

    def test_a_job_that_failed_is_not_relaunched(self):
        self.db.execute("INSERT INTO ref(repo, name, sha, tree) VALUES ('fork', 'refs/heads/staging', 's1', 'tr1')")
        self.db.execute("INSERT INTO job(kind, key, ok, detail, ended_at) VALUES ('deploy', 'tr1:fork-1', 0, 'port in use', 't')")
        a = [x.step for x in decide.plan(self.L, [], CFG) if x.change == "fork:staging"]   # not relaunched: an alert the orchestrator sees, once per key
        self.assertEqual([(x.kind, x.key) for x in a], [("alert", "deploy:tr1:fork-1")])
        self.assertIn("port in use", a[0].why)

    def test_one_deploy_per_staging_tree(self):
        self.db.execute("INSERT INTO ref(repo, name, sha, tree) VALUES ('fork', 'refs/heads/staging', 's1', 'tr1')")
        a = [x for x in decide.plan(self.L, [], CFG) if x.change == "fork:staging"]
        self.assertEqual((a[0].step.kind, a[0].step.key), ("deploy", "tr1:fork-1"))
        self.db.execute("INSERT INTO job(kind, key, ok, ended_at) VALUES ('deploy', 'tr1:fork-1', 1, 't')")
        self.assertEqual([x for x in decide.plan(self.L, [], CFG) if x.change == "fork:staging"], [])

    def test_no_deploy_under_a_live_stack_in_use(self):   # h-deploy-spares-live-judge: a judge's mobile or live-desktop keeps the live stack until its down
        self.db.execute("INSERT INTO ref(repo, name, sha, tree) VALUES ('fork', 'refs/heads/staging', 's1', 'tr1')")
        self.db.execute("INSERT INTO stack(change, live) VALUES ('h-one', 1)")
        deploy = lambda: [x.step.kind for x in decide.plan(self.L, [], CFG) if x.change == "fork:staging"]
        self.assertEqual(deploy(), ["deploy"])   # a row whose run ended (its down never ran) holds nothing
        self.run_row("i", started_at="t")
        self.assertEqual(deploy(), [])
        self.db.execute("DELETE FROM stack")   # down
        self.assertEqual(deploy(), ["deploy"])

    def test_a_track_without_deploy_skips_staging_and_its_conflict(self):   # staging exists only to deploy
        lab = Track("lab", "AlexPerrin/lab", "/nowhere", "refs/remotes/origin/main", "Up/lab", "dev", {"gate": "lab-1"}, "fork")
        cfg = Cfg(agents=2, hold="P2", tracks={**CFG.tracks, "lab": lab})
        ch = Change("hello", "lab")
        self.db.execute("INSERT INTO run(change, role, mode, input, brief, listed_at, ended_at, end_kind, record) VALUES ('hello','qa','criteria','x','b','t','t','handback','run 1: criteria agreed')")
        self.db.execute("INSERT INTO ref(repo, name, sha) VALUES ('lab', 'refs/remotes/fork/dev/hello', ?)", (TIP,))
        self.db.execute("INSERT INTO submission(change, head, tree, tcommit, at) VALUES ('hello', ?, ?, ?, 't1')", (TIP, TREE, TC))
        self.db.execute("INSERT INTO job(kind, key, ok, ended_at) VALUES ('gate', ?, 1, 't')", (f"{TREE}:lab-1",))
        self.db.execute("INSERT INTO event(at, kind, change, detail) VALUES ('t', 'merge-conflict', 'hello', ?)", (TIP[:7] + " README.md",))
        step = lambda: {a.change: a.step for a in decide.plan(self.L, [ch], cfg)}["hello"]
        self.assertEqual(step().kind, "done")   # no staging to merge into: the conflict event is not its


class Goals(Base):  # T8
    def test_measure_when_the_target_tree_moves_then_a_plan_run_when_below_target(self):
        g = Goal("server-content", "fork", 100, "query")
        self.assertEqual(decide.plan(self.L, [], CFG, [g]), [])   # no staging yet: nothing to measure
        self.db.execute("INSERT INTO ref(repo, name, sha, tree) VALUES ('fork', 'refs/heads/staging', 's1', 'tr1')")
        a = [x for x in decide.plan(self.L, [], CFG, [g]) if x.change == "goal:server-content"]
        self.assertEqual((a[0].step.kind, a[0].step.key), ("measure", "tr1:query"))
        for _ in range(3):
            self.db.execute("INSERT INTO attempt(kind, key, cause, at) VALUES ('measure', 'tr1:query', 'boom', 't')")
        a = [x for x in decide.plan(self.L, [], CFG, [g]) if x.change == "goal:server-content"]
        self.assertIn("3 starts", a[0].step.why)   # parked like any job
        self.db.execute("DELETE FROM attempt")
        self.db.execute("INSERT INTO measure(goal, tree, value, at) VALUES ('server-content', 'tr1', 38, 't')")
        a = [x for x in decide.plan(self.L, [], CFG, [g]) if x.change == "goal:server-content"]
        self.assertEqual((a[0].step.kind, a[0].step.mode), ("run", "plan"))
        ch = Change("quest-x", "fork", goal="server-content")
        self.assertEqual([x for x in decide.plan(self.L, [ch], CFG, [g]) if x.change == "goal:server-content"], [])  # something open names it
        self.db.execute("UPDATE measure SET value=100")
        self.assertEqual([x for x in decide.plan(self.L, [], CFG, [g]) if x.change == "goal:server-content"], [])   # at target

    def test_an_official_goal_archives_the_build_then_plans_the_port_below_target(self):   # observe.official writes its rows
        g = Goal("client-official", "client", 100, "official")
        cfg = Cfg(agents=2, tracks={**CFG.tracks, "client": Track("client", "x/c", "/nowhere", "refs/remotes/origin/main", "", "client", {}, "origin")})
        self.db.execute("INSERT INTO ref(repo, name, sha, tree) VALUES ('client', 'refs/remotes/origin/main', 'c1', 'tc1')")
        self.assertEqual([x for x in decide.plan(self.L, [], cfg, [g]) if x.change == "goal:client-official"], [])
        self.db.execute("INSERT INTO measure(goal, tree, value, report, at) VALUES ('client-official', '243.2', 0, 'official 243.2, released none', 't')")
        a = [x for x in decide.plan(self.L, [], cfg, [g]) if x.change == "goal:client-official"]
        self.assertEqual((a[0].step.kind, a[0].step.key), ("measure", "243.2:archive"))   # h-official-archive-protocol-tables: the build Play serves, archived first
        self.db.execute("INSERT INTO job(kind, key, change, ok, detail, ended_at) VALUES ('measure', '243.2:archive', 'client-official', 0, 'no Google Play credentials', 't')")
        a = [x for x in decide.plan(self.L, [], cfg, [g]) if x.change == "goal:client-official"]
        self.assertEqual((a[0].step.kind, a[0].step.key), ("alert", "archive:243.2"))   # a failed download is an alert
        self.assertIn("no Google Play credentials", a[0].step.why)
        self.db.execute("UPDATE job SET ok=1")
        a = [x for x in decide.plan(self.L, [], cfg, [g]) if x.change == "goal:client-official"]
        self.assertEqual((a[0].step.kind, a[0].step.mode), ("run", "plan"))


class Snapshots(unittest.TestCase):  # the recorded ledger with the definitions then (tests/fixtures/ledger-<n>.db, defs-<n>/): the pass plans what was recorded (ledger-<n>.plan)
    def test_plan_over_each_recorded_ledger(self):
        import glob
        import shutil
        import subprocess
        root = Path(__file__).resolve().parents[1]
        for f in glob.glob(str(root / "tests" / "fixtures" / "*.db")):
            with tempfile.TemporaryDirectory() as d:
                copy = Path(d) / "hd.db"
                shutil.copy(f, copy)
                defs = f[:-3].replace("ledger-", "defs-")
                out = subprocess.run([sys.executable, str(root / "harness" / "hd.py"), "tick", "--dry-run", "--offline", "--db", str(copy), "--defs", defs],
                                     capture_output=True, text=True)
                self.assertEqual(out.stdout, Path(f[:-3] + ".plan").read_text(), out.stderr)


class Retention(Base):  # H7: an artifact lives while an owner fact holds; the step that falsifies it releases it
    def released(self, ch=None, cfg=CFG):
        return [a.step.key for a in decide.plan(self.L, [ch or self.ch], cfg) if a.step.kind == "release"]

    def own(self, kind, key, owner):
        store.own(self.db, kind, key, owner)

    def test_a_new_head_releases_the_old_trees_artifacts_unless_a_run_or_card_names_them(self):
        self.submit()
        self.own("image", f"or:{TREE}", f"h-one@{TREE}")
        self.assertEqual(self.released(), [])   # the current head's
        self.db.execute("UPDATE ref SET sha='e' WHERE repo='harness'")
        self.db.execute("INSERT INTO submission(change, head, tree, tcommit, at) VALUES ('h-one', 'e', 'f', 'e', 't2')")
        self.run_row("x")
        self.assertEqual(self.released(), [])   # a live run of the change may still use it
        self.db.execute("UPDATE run SET ended_at='t', end_kind='handback'")
        self.db.execute("INSERT INTO card(change, head, steps_json, texts_json, digest) VALUES ('h-one', ?, '[]', '{}', 'd')", (TIP,))
        self.assertEqual(self.released(), [])   # the latest card names it
        self.db.execute("DELETE FROM card")
        self.assertEqual(self.released(), [f"image:or:{TREE}"])

    def test_close_merge_and_withdraw_release_the_changes_clones(self):
        self.own("worktree", "/r/.worktrees/h-one", "h-one")
        self.assertEqual(self.released(), [])
        self.db.execute("INSERT INTO landed(change, target, sha, at) VALUES ('h-one', 'refs/heads/v9', 'd', 't2')")   # merged: done
        self.assertEqual(self.released(), ["worktree:/r/.worktrees/h-one"])
        self.db.execute("DELETE FROM landed"); self.db.execute("INSERT INTO change_state(slug, closed_at) VALUES ('h-one', 't')")
        self.assertEqual(self.released(), ["worktree:/r/.worktrees/h-one"])
        self.db.execute("DELETE FROM change_state")
        self.assertEqual([a.step.key for a in decide.plan(self.L, [], CFG)], ["worktree:/r/.worktrees/h-one"])   # its definition withdrawn

    def test_a_jobs_container_goes_when_the_job_ends_a_kill_included(self):
        self.own("container", "build-h-one", "job:build:k")
        self.db.execute("INSERT INTO job(kind, key, pid, pid_start, started_at) VALUES ('build', 'k', 1, 1, 't')")
        self.assertEqual(self.released(), [])
        self.db.execute("UPDATE job SET pid=NULL, ended_at='t'")   # observe.procs: the pid gone
        self.assertEqual(self.released(), ["container:build-h-one"])

    def test_an_artifact_goes_only_when_every_owner_is_gone(self):
        self.submit()
        self.own("image", f"or:{TREE}", "other@x"); self.own("image", f"or:{TREE}", f"h-one@{TREE}")
        self.assertEqual(self.released(), [])
        self.own("image", "osrs-openrune:s1", "staging@s1")
        self.own("image", "or:s1_cabc", "staging@s1_cabc")   # a deploy's T with a Central built in: the job key and the ref name the plain tree
        self.db.execute("INSERT INTO ref(repo, name, sha, tree) VALUES ('fork', 'refs/heads/staging', 'x', 's1')")
        self.assertEqual(self.released(), [])   # staging's tree
        self.db.execute("UPDATE ref SET tree='s2' WHERE name='refs/heads/staging'")
        self.assertEqual(sorted(self.released()), ["image:or:s1_cabc", "image:osrs-openrune:s1"])

    def test_below_the_disk_level_no_build_starts(self):
        self.submit()
        self.db.execute("INSERT INTO disk(path, free, at) VALUES ('/mnt/c', ?, 't')", (40 * 10**9,))
        self.assertEqual(self.step().kind, "gate")   # no level set
        cfg = Cfg(agents=2, hold="P2", tracks=CFG.tracks, free=50)
        s = {a.change: a.step for a in decide.plan(self.L, [self.ch], cfg)}["h-one"]
        self.assertEqual(s.kind, "wait"); self.assertIn("disk: /mnt/c 40 GB free, below 50 GB", s.why)


class Authority(Base):  # A2 (close), A4 (ask)
    def test_closed_is_done_and_open_ask_waits(self):
        self.db.execute("INSERT INTO change_state(slug, closed_at) VALUES ('h-one', 't')")
        self.assertEqual(decide.plan(self.L, [self.ch], CFG), [])
        self.db.execute("DELETE FROM change_state")
        self.db.execute("INSERT INTO ask(change, text, options_json, at) VALUES ('h-one', 'which?', '[]', 't')")
        self.assertIn("question", self.step().why)

    def test_dep_waits_until_landed(self):
        dep = Change("h-dep", "harness")
        ch = Change("h-one", "harness", deps=("h-dep",))
        steps = {a.change: a.step for a in decide.plan(self.L, [ch, dep], CFG)}
        self.assertEqual(steps["h-one"].why, "dep h-dep")
        self.db.execute("INSERT INTO landed(change, target, sha, at) VALUES ('h-dep', 'refs/heads/v9', 'd', 't2')")
        steps = {a.change: a.step for a in decide.plan(self.L, [ch, dep], CFG)}
        self.assertEqual(steps["h-one"].kind, "run")

if __name__ == "__main__":
    unittest.main()
