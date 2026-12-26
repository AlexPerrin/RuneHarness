"""A shop's criterion from a wiki stock table."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "stack"))
import shop  # noqa: E402

TEXT = """==Stock==
{{StoreTableHead|sellmultiplier=1300|buymultiplier=400|delta=30}}
{{StoreLine|name=Blue cape|stock=2|restock=1000}}
{{StoreLine|name=Rune arrow|stock=∞|restock=1}}
{{StoreTableBottom}}"""


class Shop(unittest.TestCase):
    def test_a_table_with_no_title_in_brackets_asks_the_wiki_nothing(self):
        self.assertEqual(shop.named(TEXT), TEXT)   # only a name that may be a page's title, not the game's, is looked up

    def test_every_line_of_the_table_is_read_from_the_open_shop(self):
        c, = shop.criteria("Some Shop", "Valaine", TEXT, "2026-01-01")
        self.assertEqual([c["id"], c["steps"][0]["arguments"], c["steps"][-1]], ["stock", {"npcName": "Valaine", "option": "Trade"},
                         {"tool": "list_shop", "expect": {"items": [{"name": "Blue cape", "stockQuantity": 2}, {"name": "Rune arrow"}]}}])
        with self.assertRaises(SystemExit):
            shop.criteria("Some Shop", "Valaine", "no table", "2026-01-01")


if __name__ == "__main__":
    unittest.main()
