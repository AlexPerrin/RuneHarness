"""Custom ids: who keeps an id on a merge, what is never moved, and what a package numbers."""
import re
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import tests.sandbox  # noqa: F401  (the path)
import facts
import ids
import land
import publish


class Losers(unittest.TestCase):
    def losers(self, entries, upstream=(), live=()):
        return ids.losers(entries, lambda v: v, set(upstream), set(live))

    def test_upstream_keeps_its_id_then_live_then_the_first_name(self):
        a, b, c = ("obj", "a"), ("obj", "b"), ("obj", "c")
        self.assertEqual(self.losers({a: 5, b: 5}, upstream=[b]), [a])
        self.assertEqual(self.losers({a: 5, b: 5}, live=[b]), [a])
        self.assertEqual(self.losers({a: 5, b: 5, c: 5}, upstream=[c], live=[b]), [b, a])
        self.assertEqual(self.losers({a: 5, b: 5}), [b])

    def test_tables_are_apart_and_unassigned_names_are_upstreams_to_assign(self):
        self.assertEqual(self.losers({("obj", "a"): 5, ("npc", "a"): 5, ("obj", "b"): -1, ("obj", "c"): -1}), [])

    def test_past_the_clients_limit(self):
        a, b = ("obj", "a"), ("obj", "b")
        self.assertEqual(self.losers({a: 65535, b: 65534}), [a])
        self.assertEqual(self.losers({a: 65535}, upstream=[a]), [])   # not ours to move

    def test_past_the_engines_limit_of_an_area(self):
        a, b = ("area", "a"), ("area", "b")
        self.assertEqual(self.losers({a: 32767, b: 32766, ("obj", "a"): 32767}), [a])

    def test_upstreams_names_are_read_from_every_place_it_keeps_them(self):
        """Its .rscm names too: read as ours, all of them would be moved."""
        class Tool:
            collect_entries = staticmethod(lambda root: {(p.name, ""): [] for p in root.rglob("*") if p.is_file()})
        with tempfile.TemporaryDirectory() as d:
            for f in ("content/a/gamevals.toml", ".data/gamevals/obj.rscm", "content/a/Code.kt"):
                (Path(d) / f).parent.mkdir(parents=True, exist_ok=True)
                (Path(d) / f).write_text("x")
            for c in (["init", "-q"], ["add", "."], ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "x"]):
                subprocess.run(["git", "-C", d, *c], check=True)
            self.assertEqual({n for n, _ in ids.names_at(d, "HEAD", Tool)}, {"gamevals.toml", "obj.rscm"})


GIT = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "init.defaultBranch=main", "-c", "advice.detachedHead=false"]
TOOL = Path.home() / "src/OpenRune-Server/tools/scripts/fix_gameval_conflicts.py"


class Merged(unittest.TestCase):
    """Two changes that add ids to one file, on a real merge."""
    FILE = "content/a/gamevals.toml"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = self.tmp.name
        self.git("init", "-q")
        self.write("[gamevals.varp]\nold = 65534\n", "base")
        self.git("branch", "base")

    def git(self, *a, ok=(0,)):
        r = subprocess.run([*GIT, "-C", self.d, *a], capture_output=True, text=True)
        self.assertIn(r.returncode, ok, r.stderr)
        return r.stdout

    def write(self, text, message):
        p = Path(self.d) / self.FILE
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        self.git("add", ".")
        self.git("commit", "-qm", message)

    def conflict(self, ours, theirs, by_itself=False):
        self.git("checkout", "-q", "-b", "theirs", "base")
        self.write(theirs, "theirs")
        self.git("checkout", "-q", "main")
        self.write(ours, "ours")
        self.git("merge", "--no-commit", "theirs", ok=(0,) if by_itself else (1,))
        self.git("merge", "--abort")
        land.merge(self.d, "theirs", gamevals=True)
        self.assertEqual(self.git("diff", "--name-only", "--diff-filter=U"), "")
        return (Path(self.d) / self.FILE).read_text()

    def test_both_sides_lines_are_kept_and_a_section_both_opened_is_one(self):
        text = self.conflict("[gamevals.varp]\nold = 65534\na = 65533\n\n[gamevals.varbit]\nx = 65534\n",
                             "[gamevals.varp]\nold = 65534\nb = 65533\n\n[gamevals.varbit]\ny = 65534\n")
        self.assertEqual(text, "[gamevals.varp]\nold = 65534\na = 65533\nb = 65533\n\n[gamevals.varbit]\nx = 65534\ny = 65534\n")

    def test_a_name_both_sides_number_is_lives_line(self):
        text = self.conflict("[gamevals.varp]\nold = 65534\na = 56004\nb = 56005\n", "[gamevals.varp]\nold = 65534\na = -1\nb   = 60000\nc = -1\n")
        self.assertEqual(text, "[gamevals.varp]\nold = 65534\na = 56004\nb = 56005\nc = -1\n")

    def test_a_name_one_side_changed_or_removed_is_as_that_side_has_it(self):
        self.write("[gamevals.varp]\na = 1\nb = 2\nc = 3\nd = 4\n", "more")
        self.git("branch", "-f", "base")
        text = self.conflict("[gamevals.varp]\na = 11\nb = 2\nc = 3\n", "[gamevals.varp]\na = 1\nb = 22\nd = 4\n")
        self.assertEqual(text, "[gamevals.varp]\na = 11\nb = 22\n")

    def test_a_name_added_at_two_places_is_one_line_though_git_sees_no_conflict(self):
        old = "".join(f"o{n} = {n}\n" for n in range(9))
        self.write(f"[gamevals.varp]\n{old}", "more")
        self.git("branch", "-f", "base")
        text = self.conflict(f"[gamevals.varp]\n{old}a = 56004\n\n[gamevals.obj]\nx = 7\n", f"[gamevals.obj]\ny = 8\n\n[gamevals.varp]\na = -1\n{old}", by_itself=True)
        self.assertEqual(text, f"[gamevals.varp]\n{old}a = 56004\n\n[gamevals.obj]\nx = 7\ny = 8\n")

    def test_an_rscm_names_scripts_in_brackets(self):
        self.FILE = ".data/gamevals/clientscript.rscm"
        self.write("[proc,old]=1\n", "rscm")
        self.git("branch", "-f", "base")
        self.assertEqual(self.conflict("[proc,old]=1\n[proc,a]=2\n", "[proc,old]=1\n[proc,a]=-1\n[proc,b]=3\n"), "[proc,old]=1\n[proc,a]=2\n[proc,b]=3\n")

    @unittest.skipUnless(TOOL.is_file(), "upstream's tool is in the server's clone")
    def renumbered(self, ours, theirs, main="base", also=""):
        (Path(self.d) / "tools/scripts").mkdir(parents=True)
        (Path(self.d) / "tools/scripts/fix_gameval_conflicts.py").write_text(TOOL.read_text())
        (Path(self.d) / ids.MANIFEST).parent.mkdir(parents=True)
        (Path(self.d) / ids.MANIFEST).write_text("[max_ids]\nvarp = 100\n")
        self.git("add", ".")
        self.git("commit", "-qm", "tool")
        self.git("branch", "-f", "base")
        self.conflict(ours, theirs)
        if also:
            self.git("add", ".")
            self.git("commit", "-qm", "merged")
            land.merge(self.d, also, gamevals=True)

        class Repo:
            path, base = self.d, main
        return ids.renumber(Repo, self.d, "main", RuntimeError)

    def test_the_landing_numbers_what_clashes_and_what_was_written_unnumbered(self):
        """live's name keeps its id; the other name that took it, and a name written -1, get free ones."""
        moved = self.renumbered("[gamevals.varp]\nold = 65534\nlive = 65533\n", "[gamevals.varp]\nold = 65534\nmine = 65533\nlater = -1\n")
        self.assertEqual(moved, {("varp", "later"): (-1, ids.place("varp", "later", {"varp": 100})), ("varp", "mine"): (65533, ids.place("varp", "mine", {"varp": 100}))})
        self.assertIn("live = 65533", (Path(self.d) / self.FILE).read_text())

    def test_the_number_live_keeps_yields_to_the_name_upstream_gave_it_to(self):
        moved = self.renumbered("[gamevals.varp]\nold = 65534\nmine = 65533\n", "[gamevals.varp]\nold = 65534\nmine = 65532\ntheirs = 65533\n", main="theirs")
        self.assertEqual(moved, {("varp", "mine"): (65533, 65532)})   # the number main has it at
        self.assertIn("theirs = 65533", (Path(self.d) / self.FILE).read_text())

    def test_a_name_main_merged_from_our_pr_with_another_number_is_one_number_on_live(self):
        """Main's file and live's are two here; and another name of live's sits on the number main has it at."""
        (Path(self.d) / "content/b").mkdir(parents=True)
        self.git("checkout", "-q", "-b", "pr", "base")
        (Path(self.d) / "content/b/gamevals.toml").write_text("[gamevals.varp]\nmine = 30000\n")
        self.git("add", ".")
        self.git("commit", "-qm", "our PR, merged")
        self.git("checkout", "-q", "main")
        moved = self.renumbered("[gamevals.varp]\nold = 65534\nmine = 65533\nother = 30000\n", "[gamevals.varp]\nold = 65534\nz = 1\n", main="pr", also="pr")
        text = [(Path(self.d) / f).read_text() for f in (self.FILE, "content/b/gamevals.toml")]
        self.assertEqual([re.findall(r"mine = (\d+)", t) for t in text], [["65533"], ["65533"]])
        self.assertEqual(moved, {})

    def moving_main(self, main):
        """One merge numbered with main where the merge has it, then with tips past it: one that drops a name over the limit, one
        that gives numbers of ours to other names, one that has names of ours at other numbers."""
        varps = lambda **names: "[gamevals.varp]\n" + "".join(f"{n} = {v}\n" for n, v in names.items())
        self.write(varps(old=65534, over=65574), "over the limit")
        new, theirs = ids.place("varp", "later", {"varp": 100}), dict(old=65534, over=65574, theirs=65532)
        moved = self.renumbered(varps(old=65534, over=65574, mine=65533, later=-1), varps(**theirs), main=main)
        self.assertEqual(moved, {("varp", "later"): (-1, new)})
        merged = (Path(self.d) / self.FILE).read_text()
        for tip in (dict(old=65534), {**theirs, "clash": 65533, "taken": new}, {**theirs, "mine": 40000, "later": 40001}):
            with self.subTest(tip=tip):
                self.git("reset", "-q", "--hard", "main")
                self.git("checkout", "-q", "-B", "tip", main)
                self.write(varps(**tip), "main moves on")
                self.git("checkout", "-q", "main")
                land.merge(self.d, "theirs", gamevals=True)

                class Repo:
                    path, base = self.d, "tip"
                self.assertEqual(ids.renumber(Repo, self.d, "main", RuntimeError), moved)
                self.assertEqual((Path(self.d) / self.FILE).read_text(), merged)

    def test_a_merge_of_main_is_numbered_the_same_wherever_its_tip_is(self):
        self.moving_main("theirs")

    def test_a_branch_that_brings_nothing_of_main_is_numbered_by_what_live_has_of_it(self):
        self.moving_main("base")

    def test_an_area_is_numbered_within_the_engines_limit(self):
        moved = self.renumbered("[gamevals.varp]\nold = 65534\n\n[gamevals.area]\nlive = 32766\n",
                                "[gamevals.varp]\nold = 65534\nv = -1\n\n[gamevals.area]\nclash = 32766\nfar = 65534\nnew = -1\n")
        self.assertEqual({k: new for k, (_, new) in moved.items()},
                         {**{("area", n): ids.place("area", n, {}) for n in ("clash", "far", "new")}, ("varp", "v"): ids.place("varp", "v", {"varp": 100})})
        self.assertTrue(all(new <= 32766 for (table, _), (_, new) in moved.items() if table == "area"))


class Place(unittest.TestCase):
    def test_a_number_is_out_of_reach_of_the_top_and_of_the_caches_growth(self):
        reserved = {"loc": 63946, "varp": 6276}
        for table in ("loc", "varp", "area", "enum", "models"):
            low, high = {**ids.RESERVED, **reserved}.get(table, -1), ids.limit(table)
            for n in range(200):
                number = ids.place(table, f"name_{n}", reserved)
                self.assertGreater(number - low, (high - low) // 4)
                self.assertGreaterEqual(high - number, (high - low) // 4)

    def test_a_name_has_one_number_wherever_it_is_free(self):
        first = ids.place("varp", "a", {"varp": 6276})
        self.assertEqual(first, ids.place("varp", "a", {"varp": 6276}, {first - 1, 65534}))
        self.assertNotEqual(first, ids.place("varp", "a", {"varp": 6276}, {first}))
        self.assertNotEqual(first, ids.place("varp", "b", {"varp": 6276}))

    def test_a_full_table_ends(self):
        with self.assertRaisesRegex(SystemExit, "no free number for varp.a"):
            ids.place("varp", "a", {"varp": 65530}, range(65536))


@unittest.skipUnless(TOOL.is_file(), "upstream's tool is in the server's clone")
class Package(unittest.TestCase):
    """What `hd ready` does with a package's numbers, on branches of one repo; GitHub's answer is given."""
    FILE = "content/a/gamevals.toml"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = self.tmp.name
        subprocess.run([*GIT, "init", "-q", self.d], check=True)
        (Path(self.d) / ".git/info/exclude").write_text(".worktrees/\n__pycache__/\n")
        self.repo = facts.Repo("fork", self.d, "fork", "staging", "refs/heads/main", upstream="Up/server", gamevals=True)
        self.commit("main", {ids.SCRIPT: TOOL.read_text(), ids.MANIFEST: "[max_ids]\nvarp = 100\n"}, old=65534)
        self.prs = []
        patch = mock.patch.object(publish, "gh", lambda url: self.prs)
        patch.start()
        self.addCleanup(patch.stop)

    def git(self, *a):
        return subprocess.run([*GIT, "-C", self.d, *a], capture_output=True, text=True, check=True).stdout.strip()

    def commit(self, branch, files=(), **names):
        """The branch, from where the checkout is or as it stands, with these names and no other."""
        self.git("checkout", "-q", *([] if self.git("branch", "--list", branch) else ["-B"]), branch)
        for f, text in {**dict(files), self.FILE: "[gamevals.varp]\n" + "".join(f"{n} = {v}\n" for n, v in names.items())}.items():
            (Path(self.d) / f).parent.mkdir(parents=True, exist_ok=True)
            (Path(self.d) / f).write_text(text)
        self.git("add", ".")
        self.git("commit", "-qm", f"feat: {branch}")
        return self.git("rev-parse", "HEAD")

    def settle(self, branch, *beneath):
        self.git("checkout", "-q", "--detach")
        out = ids.settle(self.repo, branch, branch, beneath)
        self.git("worktree", "remove", "--force", f".worktrees/{branch}")
        return out

    def given(self, branch):
        return {n: int(v) for n, v in re.findall(r"(?m)^(\w+) = (-?\d+)$", self.git("show", f"{branch}:{self.FILE}"))}

    def test_only_a_number_that_is_not_its_own_to_have_moves(self):
        self.commit("x", old=65534, free=60000, new=-1, low=7, high=65535, taken=61000, twin=60000)
        self.commit("main", old=65534, theirs=61000)
        plan, unread = self.settle("x")
        self.assertEqual({n: why for (_, n), (_, _, why) in plan.items()},
                         {"new": "new", "low": "the cache's own", "high": "past the limit", "taken": "upstream main gives it to theirs", "twin": "this package gives it to free"})
        now = self.given("x")
        self.assertEqual((now["old"], now["free"], unread), (65534, 60000, []))
        self.assertEqual({n: now[n] for _, n in plan}, {n: ids.place("varp", n, {"varp": 100}) for _, n in plan})
        self.assertEqual(self.settle("x"), ({}, []))   # nothing left to write

    def test_what_it_builds_on_keeps_its_numbers_and_so_does_the_name_main_has(self):
        self.commit("base-pr", old=65534, under=61000)
        self.commit("x", old=65534, under=61000, mine=60000)
        self.commit("main", old=65534, theirs=61000)
        self.assertEqual(self.settle("x", "base-pr"), ({}, []))
        self.assertEqual(ids.lost(self.repo, "x", ["base-pr"]), [])
        self.assertEqual(ids.lost(self.repo, "base-pr"), ["varp.under 61000 (theirs)"])
        self.settle("base-pr")
        moved = self.given("base-pr")["under"]
        self.git("checkout", "-q", "x")
        self.git("merge", "-q", "-X", "ours", "base-pr")   # a conflict in the file, taken either way
        self.assertEqual(self.given("x")["under"], 61000)
        self.assertEqual(self.settle("x", "base-pr")[0], {("varp", "under"): (61000, moved, "it is not this package's to number")})
        self.assertEqual(self.given("x"), {"old": 65534, "under": moved, "mine": 60000})

    def test_a_number_an_open_pr_adds_is_taken_and_its_script_is_not_run(self):
        theirs = self.commit("pr", {ids.SCRIPT: "raise SystemExit('a stranger\\'s code ran')\n"}, old=65534, theirs=60000)
        self.git("checkout", "-q", "main")
        ours = self.commit("x", old=65534, mine=60000, other=59000)
        pr = lambda n, sha, ref, login: {"number": n, "head": {"sha": sha, "ref": ref}, "user": {"login": login}}
        self.prs = [pr(1, ours, "x", "AlexPerrin"), pr(2, theirs, "pr", "someone"), pr(3, "0" * 40, "gone", "someone")]
        plan, unread = self.settle("x")
        self.assertEqual((list(plan), unread), ([("varp", "mine")], ["#3"]))
        self.assertEqual(plan["varp", "mine"][2], "#2 gives it to theirs")

    def test_github_silent_is_said(self):
        self.commit("x", old=65534, mine=60000)
        self.prs = None
        self.assertEqual(self.settle("x"), ({}, ["upstream's open PRs: GitHub did not answer"]))


if __name__ == "__main__":
    unittest.main()
