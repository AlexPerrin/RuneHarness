"""A server change's formatting (land.py format_branch, format_merge; stack/ktlint.py), over a ktlint whose one rule is no blank line after another."""
import hashlib
import os

from tests.sandbox import ROOT, Sandbox, sh

JAVA = """#!/usr/bin/env python3
import os, re, sys
from pathlib import Path
jar = Path(sys.argv[sys.argv.index("-jar") + 1])
with open(os.environ["SANDBOX"] + "/ran", "a") as f:
    f.write(" ".join([jar.name, Path(".editorconfig").read_text().strip(), *sorted(map(str, Path().rglob("*.kt")))]) + "\\n")
if os.path.exists(os.environ["SANDBOX"] + "/dies"): sys.exit("Error: Could not reserve enough space for the heap")
bad = 0
for p in Path().rglob("*.kt"):
    text = p.read_text()
    if "((" in text: print(f"{p}:1:1: Not a valid Kotlin file"); bad = 1
    else: p.write_text(re.sub(r"\\n{3,}", "\\n\\n", text))
sys.exit(bad)
"""
CHECK = """#!/usr/bin/env python3
import os, subprocess
from pathlib import Path
open(os.environ["SANDBOX"] + "/checked", "a").write(os.environ["HD_TREE"] + "\\n")
files = subprocess.run(["git", "diff", "--name-only", os.environ["HD_LIVE"], "HEAD"], capture_output=True, text=True).stdout.split()
bad = [f for f in files if f.endswith(".kt") and "\\n\\n\\n" in Path(f).read_text()]
print("\\n".join(f"FAIL lint/formatting {f} -> format it" for f in bad)); raise SystemExit(bool(bad))
"""
LOOSE, TIGHT = "a\n\n\nb\n", "a\n\nb"
KT = "m/src/main/kotlin/{}.kt"


class Format(Sandbox):
    def setUp(self):
        super().setUp()
        self.version("1.5.0")
        (self.d / "bin").mkdir()
        (self.d / "bin/java").write_text(JAVA)
        (self.d / "bin/java").chmod(0o755)
        self.env |= {"PATH": f"{self.d}/bin:{os.environ['PATH']}", "MAVEN_CENTRAL": f"file://{self.d}/maven", "OPENRUNE_CHECK_CACHE": str(self.d / "cache")}
        self.write_config(format=f'python3 "{ROOT}/stack/ktlint.py"')
        self.put(self.server, **{"check": CHECK, "conventions.gradle.kts": 'ktlint("1.5.0")\n', ".editorconfig": "rules\n", KT.format("Old"): LOOSE, KT.format("Both"): "a\nb\nc\nd\ne\n"})
        self.git("server", "push", "-q", "origin", "main")
        self.git("server", "push", "-q", "fork", "main:staging")
        self.git("server", "fetch", "-q", "--all")

    def version(self, v):
        d = self.d / f"maven/com/pinterest/ktlint/ktlint-cli/{v}"
        d.mkdir(parents=True)
        (d / f"ktlint-cli-{v}-all.jar").write_text(v)
        (d / f"ktlint-cli-{v}-all.jar.sha256").write_text(hashlib.sha256(v.encode()).hexdigest())

    def put(self, w, **files):
        for name, text in files.items():
            (w / name).parent.mkdir(parents=True, exist_ok=True)
            (w / name).write_text(text)
        sh(w, "git", "add", ".", env=self.env)
        sh(w, "git", "commit", "-qm", "code", env=self.env)

    def code(self, slug="x", **files):
        self.change(slug)
        w = self.d / "server/.worktrees" / slug
        self.git("server", "worktree", "add", "-q", "-b", f"dev/{slug}", w, "refs/remotes/origin/main")
        self.put(w, **files)
        return w

    def move_live(self, **files):
        w = self.d / "other"
        sh(self.d, "git", "clone", "-q", "-b", "staging", "server-fork.git", "other", env=self.env)
        self.put(w, **files)
        sh(w, "git", "push", "-q", "origin", "staging", env=self.env)

    def lines(self, name):
        return (self.d / name).read_text().splitlines() if (self.d / name).exists() else []

    def test_a_change_whose_only_fault_is_its_formatting_is_checked_once_and_passes(self):
        w = self.code(**{KT.format("New"): LOOSE, "notes.txt": LOOSE})
        before = sh(w, "git", "rev-parse", "HEAD", env=self.env)
        (w / "typed.txt").write_text("not committed")
        self.land("x", "--check")
        self.assertEqual(len(self.lines("checked")), 1)
        self.assertEqual(self.lines("ran"), [f"1.5.0.jar rules {KT.format('New')}"])   # the change's Kotlin alone: upstream's Old.kt is left as it is
        self.assertEqual(sh(w, "git", "rev-parse", "HEAD^", env=self.env), before)
        self.assertEqual(sh(w, "git", "diff", "--name-only", "HEAD^", "HEAD", env=self.env), KT.format("New"))
        self.assertEqual((w / KT.format("New")).read_text().strip(), TIGHT)
        self.assertEqual(sh(w, "git", "status", "--porcelain", env=self.env), "?? typed.txt")
        head = sh(w, "git", "rev-parse", "HEAD", env=self.env)
        self.land("x", "--check")
        self.assertEqual((sh(w, "git", "rev-parse", "HEAD", env=self.env), len(self.lines("checked"))), (head, 1))   # nothing left to format: no commit, the same tree
        self.hd("ready", "x")
        self.judge("x")
        self.land("x")
        self.assertEqual((self.at_live(KT.format("New")), len(self.lines("checked"))), (TIGHT, 1))

    def test_a_branch_no_worktree_has_is_formatted_too(self):
        w = self.code(**{KT.format("New"): LOOSE})
        self.git("server", "worktree", "remove", w)
        self.land("x", "--check")
        self.assertEqual(self.git("server", "show", f"dev/x:{KT.format('New')}"), TIGHT)

    def test_uncommitted_work_in_the_way_is_named_and_kept(self):
        w = self.code(**{KT.format("New"): LOOSE})
        (w / KT.format("New")).write_text("typed since\n")
        self.assertIn("FAIL land/uncommitted", self.land("x", "--check", ok=1))
        self.assertEqual((w / KT.format("New")).read_text(), "typed since\n")
        self.assertEqual(self.lines("checked"), [])

    def test_what_only_the_merge_holds_is_formatted_there_and_the_landing_makes_the_same_tree(self):
        self.code(**{KT.format("Both"): "a\nb\nc\nd\ne\n\nmine\n"})
        self.move_live(**{KT.format("Both"): "live\n\n\na\nb\nc\nd\ne\n"})   # each side alone is as its own branch has it
        self.land("x", "--check")
        self.assertEqual(self.git("server", "show", f"dev/x:{KT.format('Both')}"), "a\nb\nc\nd\ne\n\nmine")
        self.hd("ready", "x")
        self.judge("x")
        self.land("x")
        self.assertEqual(self.at_live(KT.format("Both")), "live\n\na\nb\nc\nd\ne\n\nmine")
        self.assertEqual(len(self.lines("checked")), 1)

    def test_lives_version_is_followed_and_a_jar_downloaded_once(self):
        self.code(**{KT.format("New"): LOOSE})
        self.version("2.0.0")
        self.move_live(**{"conventions.gradle.kts": 'ktlint("2.0.0")\n', ".editorconfig": "newer\n"})
        self.land("x", "--check")
        self.assertEqual(self.lines("ran"), [f"2.0.0.jar newer {KT.format('New')}"])
        self.env["MAVEN_CENTRAL"] = "file:///nowhere"
        self.code("y", **{KT.format("Other"): LOOSE})
        self.land("y", "--check")

    def test_a_formatter_that_cannot_run_says_nothing_of_the_change_and_what_it_cannot_read_is_the_builds(self):
        w = self.code(**{KT.format("New"): LOOSE})
        (self.d / "dies").write_text("")
        self.assertIn("could not run", self.land("x", "--check", ok=75))
        (self.d / "dies").unlink()
        jar = next((self.d / "maven").rglob("*.jar"))
        jar.write_text("another")
        (self.d / "cache/ktlint/1.5.0.jar").unlink()
        self.assertIn("is not what its .sha256 says", self.land("x", "--check", ok=75))
        jar.write_text("1.5.0")
        self.assertEqual(self.lines("checked"), [])
        self.put(w, **{KT.format("Broken"): "((\n"})
        self.land("x", "--check")
        self.assertEqual((w / KT.format("New")).read_text().strip(), TIGHT)
