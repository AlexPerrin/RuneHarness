"""Custom ids on a merge: who keeps an id, what is never moved."""
import subprocess
import tempfile
import unittest
from pathlib import Path

import tests.sandbox  # noqa: F401  (the path)
import ids
import land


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
    def renumbered(self, ours, theirs, main="base"):
        (Path(self.d) / "tools/scripts").mkdir(parents=True)
        (Path(self.d) / "tools/scripts/fix_gameval_conflicts.py").write_text(TOOL.read_text())
        (Path(self.d) / ids.MANIFEST).parent.mkdir(parents=True)
        (Path(self.d) / ids.MANIFEST).write_text("[max_ids]\nvarp = 100\n")
        self.git("add", ".")
        self.git("commit", "-qm", "tool")
        self.git("branch", "-f", "base")
        self.conflict(ours, theirs)

        class Repo:
            path, base = self.d, main
        return ids.renumber(Repo, self.d, "main", RuntimeError)

    def test_the_landing_numbers_what_clashes_and_what_was_written_unnumbered(self):
        """live's name keeps its id; the other name that took it, and a name written -1, get free ones."""
        moved = self.renumbered("[gamevals.varp]\nold = 65534\nlive = 65533\n", "[gamevals.varp]\nold = 65534\nmine = 65533\nlater = -1\n")
        self.assertEqual(moved, {("varp", "later"): (-1, 65532), ("varp", "mine"): (65533, 65531)})
        self.assertIn("live = 65533", (Path(self.d) / self.FILE).read_text())

    def test_the_number_live_keeps_yields_to_the_name_upstream_gave_it_to(self):
        moved = self.renumbered("[gamevals.varp]\nold = 65534\nmine = 65533\n", "[gamevals.varp]\nold = 65534\nmine = 65532\ntheirs = 65533\n", main="theirs")
        self.assertEqual(moved, {("varp", "mine"): (65533, 65532)})
        self.assertIn("theirs = 65533", (Path(self.d) / self.FILE).read_text())

    def test_an_area_is_numbered_within_the_engines_limit(self):
        moved = self.renumbered("[gamevals.varp]\nold = 65534\n\n[gamevals.area]\nlive = 32766\n",
                                "[gamevals.varp]\nold = 65534\nv = -1\n\n[gamevals.area]\nclash = 32766\nfar = 65534\nnew = -1\n")
        self.assertEqual({k: new for k, (_, new) in moved.items()},
                         {("area", "clash"): 32765, ("area", "far"): 32764, ("area", "new"): 32763, ("varp", "v"): 65533})


if __name__ == "__main__":
    unittest.main()
