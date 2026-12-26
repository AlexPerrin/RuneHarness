"""A wiki transcript to its scenarios."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "stack"))
import dialogue  # noqa: E402

TEXT = """{{Transcript|npc}}
==Standard dialogue==
===Before the quest===
* '''Bob:''' Can I help you at all?
* {{topt|Yes, what are you selling?}}
** '''Player:''' Yes, what are you selling?
** {{tact|[[Bob's Shop.]] opens.}}
* {{topt|Not at the moment}}
** '''Player:''' Not at the moment.
** '''Bob:''' I havent{{sic}} got all day.
** {{tact|end}}
==Overhead dialogue==
* '''Bob:''' {{overhead|Hey!}}
"""


class Generated(unittest.TestCase):
    def test_each_way_through_a_section_is_a_scenario_of_its_lines_and_options(self):
        shop, no = dialogue.criteria("Bob", TEXT, "2026-01-01")
        self.assertEqual([shop["id"], no["id"]], ["before-the-quest-yes-what-are-you-selling", "before-the-quest-not-at-the-moment"])
        menu = {"type": "options", "options": [{"option": 1, "text": "Yes, what are you selling?"}, {"option": 2, "text": "Not at the moment"}]}
        self.assertEqual(no["steps"], [
            {"tool": "interact_npc", "arguments": {"npcName": "Bob", "option": "Talk-to"}},
            {"tool": "wait_for", "arguments": {"condition": "dialogue", "timeoutMs": 60000}},
            {"tool": "get_dialogue", "expect": {"type": "npc", "speaker": "Bob", "text": "Can I help you at all?"}},
            {"tool": "continue_dialogue", "expect": menu},
            {"tool": "select_option", "arguments": {"option": 2}},
            {"tool": "wait_for", "arguments": {"condition": "ticks", "value": 2}},
            {"tool": "get_dialogue", "expect": {"type": "player", "text": "Not at the moment."}},
            {"tool": "continue_dialogue", "expect": {"type": "npc", "speaker": "Bob", "text": "I havent got all day."}},
            {"tool": "continue_dialogue", "expect": {"type": "none"}}])
        self.assertEqual(shop["steps"][-1], {"tool": "get_dialogue", "expect": {"type": "player", "text": "Yes, what are you selling?"}})
        self.assertIn("then: Bob's Shop. opens. (add the step that reads it)", shop["text"])
        self.assertIn("section Standard dialogue/Before the quest", no["source"])

    def test_a_section_the_transcript_lacks_is_refused_with_those_it_has(self):
        with self.assertRaises(SystemExit) as e:
            dialogue.criteria("Bob", TEXT, "d", only=["After"])
        self.assertIn("it has: Standard dialogue/Before the quest", str(e.exception))


if __name__ == "__main__":
    unittest.main()
