"""Custom ids on a merge: who keeps an id, what is never moved."""
import subprocess
import tempfile
import unittest
from pathlib import Path

import tests.sandbox  # noqa: F401  (the path)
import ids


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

    def test_upstreams_names_are_read_from_every_place_it_keeps_them(self):
        """Its .rscm names too: read as ours, all of them would be moved."""
        class Tool:
            collect_entries = staticmethod(lambda root: [(p.name, "") for p in root.rglob("*") if p.is_file()])
        with tempfile.TemporaryDirectory() as d:
            for f in ("content/a/gamevals.toml", ".data/gamevals/obj.rscm", "content/a/Code.kt"):
                (Path(d) / f).parent.mkdir(parents=True, exist_ok=True)
                (Path(d) / f).write_text("x")
            for c in (["init", "-q"], ["add", "."], ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "x"]):
                subprocess.run(["git", "-C", d, *c], check=True)
            self.assertEqual({n for n, _ in ids.names_at(d, "HEAD", Tool)}, {"gamevals.toml", "obj.rscm"})


if __name__ == "__main__":
    unittest.main()
