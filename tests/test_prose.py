"""What an agent reads names only commands this harness has (REQUIREMENTS M5, H1): a script it names exists and is not v9's."""
import glob
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
READ = [".claude/skills/*/SKILL.md", ".claude/agents/*.md", "harness/brief/*.md", "tracks/fork/track.md", "tracks/client/track.md", "tracks/lab/track.md", "tracks/central/track.md", "tracks/filestore/track.md"]
V9 = r"track\.sh|tracks/\w+/(?:server|gate)/|--track server|hd submit"


def wrong(text: str) -> list:
    named = re.findall(r"(?<![\w/.~-])((?:harness|stack|tracks)/[\w./-]+\.(?:py|sh|md))", text)
    return re.findall(V9, text) + [n for n in named if not os.path.exists(os.path.join(ROOT, n))]


class Prose(unittest.TestCase):
    def test_every_script_named_is_v10s(self):
        files = [f for g in READ for f in glob.glob(os.path.join(ROOT, g))]
        self.assertTrue(files)
        for f in files:
            with self.subTest(os.path.relpath(f, ROOT)), open(f) as text:
                self.assertEqual([], wrong(text.read()))

    def test_it_refuses_what_v9_named(self):
        for line in ("`tracks/fork/track.sh log live`", "`tracks/fork/server/text.py dupes`", "`hd new x --track server`", "`stack/gone.py up`"):
            self.assertTrue(wrong(line), line)


if __name__ == "__main__":
    unittest.main()
