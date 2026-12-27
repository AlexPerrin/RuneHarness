"""The track scripts' shell: no check pipes a command into a grep that exits early (-q, -m, -l, -L). Under pipefail the writer's
SIGPIPE then fails a check that matched (fault 695); grep PATTERN >/dev/null reads to the end."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PIPED = re.compile(r"(?<!\|)\|&?(?!\|)(?:\s|\\\n)*(?:LC_ALL=\S+\s+)?[efz]?grep((?:\s+-\S+)+)")
EARLY = re.compile(r"\s(-[A-Za-z]*[qmlL]|--(quiet|silent|max-count|files-with))")


def early(text):
    return [m[0].strip() for m in PIPED.finditer(re.sub(r"(?m)^\s*#.*$", "", text)) if EARLY.search(m[1])]


class EarlyGrep(unittest.TestCase):
    def test_no_track_script_pipes_into_an_early_exiting_grep(self):
        self.assertEqual([len(early(t)) for t in ("a | grep -q x", "a |\n  grep -F -m1 x", "a | grep x >/dev/null", "a || grep -q x f", "grep -q x f")], [1, 1, 0, 0, 0])
        scripts = {}
        for f in (ROOT / "tracks").rglob("*"):
            if f.is_file() and re.match(rb"#!.*\b(ba)?sh\b", (b := f.read_bytes())): scripts[str(f.relative_to(ROOT))] = b.decode()
        self.assertIn("tracks/fork/build/build.sh", scripts)
        self.assertEqual({f: e for f, t in scripts.items() if (e := early(t))}, {})


if __name__ == "__main__":
    unittest.main()
