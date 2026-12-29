"""A wiki transcript to its scenarios."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "stack"))
import dialogue  # noqa: E402
import verify  # noqa: E402

TEXT = """{{Transcript|npc}}
==Standard dialogue==
===Before the quest===
* '''Bob:''' Can I help you at all?
* {{topt|Yes, what are you selling?}}
** '''Player:''' Yes, what are you selling?
** {{tact|[[Bob's Shop.]] opens.}}
* {{topt|Not at the moment}}
** '''Player:''' Not at the moment.
** '''Bob:''' I havent{{sic|Missing apostrophe}} got all day.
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

    def test_a_way_that_returns_to_what_the_transcript_has_shown_is_followed_and_what_is_left_is_counted(self):
        text = """==Talk==
* '''Bob:''' Hello.
* {{topt|Tell me more}}
** '''Bob:''' It is old.
** {{topt|How old?}}
*** '''Bob:''' Very.
*** {{tact|initial}}
** {{topt|Never mind}}
*** {{tact|previous}}
* {{topt|Anything else?}}
** '''Bob:''' No.
** {{tact|other}}
* {{topt|A gift?}}
** {{tcond|If the player is rich:}}
*** '''Bob:''' You have enough.
*** {{tact|continues}}
** {{tcond|Otherwise:}}
*** '''Bob:''' Take this.
*** {{tact|receives=a [[coin]]}}
* {{topt|Bye}}
** '''Bob:''' Bye.
** {{tact|end}}
==Again==
* {{topt|Bye}}
** {{tact|above}}
* {{topt|Wares?}}
** {{tact|opens=Bob's Wares}}
"""
        rows = {r["id"]: r for r in dialogue.criteria("Bob", text, "d")}
        first = {"type": "options", "options": [{"option": n, "text": t} for n, t in enumerate(["Tell me more", "Anything else?", "A gift?", "Bye"], 1)]}
        self.assertEqual(rows["talk-tell-me-more-how-old"]["steps"][-1], {"tool": "continue_dialogue", "expect": first})   # the initial options, read and not picked
        self.assertEqual(rows["talk-tell-me-more-never-mind"]["steps"][-1]["expect"], first)   # nothing said since the pick: the menu before
        self.assertEqual(rows["talk-anything-else"]["steps"][-1]["expect"], {"type": "options", "options": [{"text": "Tell me more"}, {"text": "A gift?"}, {"text": "Bye"}]})
        self.assertEqual(rows["talk-a-gift"]["then"], "cases")   # which case holds is the account's state: a run writes it
        gift = dialogue.criteria("Bob", "==Gift==\n* '''Bob:''' Take this.\n* {{tact|receives=a [[Clue scroll (easy)|clue]]}}\n* {{tact|receives=some stuff}}\n", "d")[0]
        self.assertEqual(gift["steps"][-1], {"tool": "get_inventory", "arguments": {"inventoryId": 93}, "expect": {"items": [{"name": "Clue scroll (easy)"}]}})
        self.assertIn("then: Clue scroll (easy) is in the inventory", gift["text"])
        self.assertEqual([s["expect"] for s in rows["again-bye"]["steps"][-2:]], [{"type": "npc", "speaker": "Bob", "text": "Bye."}, {"type": "none"}])   # same as above
        self.assertFalse([r["id"] for r in rows.values() if r.get("then") and r["id"] not in ("again-wares", "talk-a-gift")])
        self.assertEqual(dialogue.stops(text), (7, {"state": 7}))   # two sections, neither the Standard dialogue: each starts from what its heading names
        one = text.replace("==Talk==", "==Standard dialogue==")
        self.assertEqual(dialogue.stops(one), (7, {"cases": 1, "state": 2}))
        self.assertEqual(dialogue.stops(one.split("==Again==")[0]), (5, {"cases": 1}))
        self.assertEqual(dialogue.stops("==Standard dialogue==" + text.split("==Again==")[1]), (2, {"returns": 1, "opens": 1}))   # alone, its 'above' has nothing above
        self.assertEqual(dialogue.stops("==Standard dialogue==" + text.split("==Again==")[1], "bob", {"Bob's Wares.": "Bob"}), (2, {"returns": 1}))   # his own shop is read with the shop's steps
        self.assertEqual(dialogue.stops("==Standard dialogue==" + text.split("==Again==")[1], "Bob", {"Bob's Wares": "Alice"}), (2, {"returns": 1, "opens": 1}))   # another's is a run's to find out

    def test_previous_straight_under_an_option_is_the_menu_before_and_after_an_answer_the_one_it_is_on(self):
        text = ("==Standard dialogue==\n* '''Bob:''' Which?\n* {{topt|Small.}}\n** '''Bob:''' Here.\n** {{tact|previous}}\n* {{topt|Next.}}\n** {{tselect|Select an option}}\n"
                "** {{topt|Large.}}\n*** '''Bob:''' Here.\n*** {{tact|previous}}\n** {{topt|Previous.}}\n*** {{tact|previous}}\n** {{topt|Next.}}\n"
                "*** {{topt|Huge.}}\n**** '''Bob:''' Here.\n**** {{tact|previous2}}\n*** {{topt|Something else.}}\n**** {{tact|previous}}\n")
        ends = [[o["text"] for o in r["steps"][-1]["expect"]["options"]] for r in dialogue.criteria("Bob", text, "day")]
        one, two = ["Small.", "Next."], ["Large.", "Previous.", "Next."]
        self.assertEqual(ends, [one, two, one, two, two])
        self.assertEqual(dialogue.stops(text), (5, {}))
        alone = "==Standard dialogue==\n* '''Bob:''' Yes?\n* {{topt|Something else.}}\n** {{tact|previous}}\n"
        self.assertEqual(dialogue.stops(alone), (1, {"returns": 1}))   # no menu shown before it: a run's to find
        self.assertNotIn("expect", dialogue.criteria("Bob", alone, "day")[0]["steps"][-1])

    def test_a_way_the_game_picks_and_a_section_under_its_own_heading_are_not_whole(self):
        pick = "==Standard dialogue==\n* {{trandom}}\n* {{topt|Dialogue 1}}\n** '''Guard:''' Obey!\n** {{tact|end}}\n* {{topt|Dialogue 2}}\n** '''Guard:''' Move!\n** {{tact|end}}\n"
        self.assertEqual(dialogue.stops(pick), (1, {}))   # one scenario: whichever line the game picks, then its end
        read = dialogue.criteria("Guard", pick, "day")[0]["steps"][2:]
        self.assertEqual(read[0]["expect"], {"any": [{"type": "npc", "speaker": "Guard", "text": "Obey!"}, {"type": "npc", "speaker": "Guard", "text": "Move!"}]})
        self.assertEqual(read[1], {"tool": "continue_dialogue", "expect": {"type": "none"}})
        self.assertEqual(verify.differs(read[0]["expect"], {"type": "npc", "speaker": "Guard", "text": "Move!"}), "")
        self.assertIn("none of the 2", verify.differs(read[0]["expect"], {"type": "npc", "speaker": "Guard", "text": "Halt!"}))
        more = pick.replace("** '''Guard:''' Move!", "** '''Guard:''' Move!\n** '''Player:''' Sorry.")
        self.assertEqual(dialogue.stops(more), (1, {"random": 1}))   # a pick that says more: its first line is read, a run writes the rest
        trade = "==Standard dialogue==\n* '''Guard:''' Hello.\n* {{tact|end}}\n==Trade==\n* '''Guard:''' Not today.\n* {{tact|end}}\n"
        self.assertEqual(dialogue.stops(trade), (2, {"state": 1}))
        self.assertEqual(dialogue.stops(trade, starts={"trade": "Trade"}), (2, {}))   # a heading that is another option of the NPC: opened by it
        self.assertEqual(dialogue.criteria("Guard", trade, "day", starts={"trade": "Trade"})[1]["steps"][0]["arguments"]["option"], "Trade")
        under = "==Standard dialogue==\n===After the quest===\n* '''Boulder:''' Hey, friend!\n* {{tact|end}}\n"
        self.assertEqual(dialogue.stops(under), (1, {"state": 1}))
        over = "==Overhead dialogue==\n* '''Guard:''' Hello there.\n* {{tact|end}}\n"
        self.assertEqual(dialogue.stops(over), (1, {"state": 1}))

    def test_a_unit_has_a_place_only_where_every_spawn_of_its_name_is_in_one_map_square(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "harness"))
        import facts
        from unittest import mock
        unit = {"symbols": ["npc.a", "npc.b"]}
        with mock.patch.object(facts, "held", return_value={"npc.a@3200,3200,0", "npc.b@3210,3205,0", "npc.c@100,100,0"}):
            self.assertEqual(facts.place(None, "x", unit), [3200, 3200, 0])
            self.assertEqual(facts.place(None, "x", {**unit, "at": [1, 2, 0]}), [1, 2, 0])   # a recording says where
        with mock.patch.object(facts, "held", return_value={"npc.a@3200,3200,0", "npc.b@2000,3205,0"}):
            self.assertEqual(facts.place(None, "x", unit), [])   # two NPCs of one name: nothing says which the transcript is of

    def test_cases_of_one_line_are_any_of_them_and_longer_ones_are_left_to_a_run(self):
        text = ("==Standard dialogue==\n* '''Player:''' Hello.\n* {{tcond|If not in uniform:}}\n** '''Captain:''' Get in uniform!\n"
                "* {{tcond|If in uniform:}}\n** '''Captain:''' Go guard something!\n* '''Player:''' Ok.\n* {{tact|end}}\n")
        self.assertEqual(dialogue.stops(text), (1, {}))
        read = [s.get("expect") for s in dialogue.criteria("Captain", text, "day")[0]["steps"][2:]]
        self.assertEqual(read[1], {"any": [{"type": "npc", "speaker": "Captain", "text": "Get in uniform!"}, {"type": "npc", "speaker": "Captain", "text": "Go guard something!"}]})
        self.assertEqual(read[2], {"type": "player", "text": "Ok."})
        longer = text.replace("** '''Captain:''' Go guard something!", "** '''Captain:''' Go guard something!\n** '''Player:''' Yes sir.")
        self.assertEqual(dialogue.stops(longer), (1, {"cases": 1}))

    def test_an_options_condition_is_never_said_and_leaves_its_ways_to_a_run(self):
        text = ("==Standard dialogue==\n* '''Bob:''' Yes?\n* {{topt|Bye.}}\n** {{tact|end}}\n"
                "* {{topt|cond=If the player has a [[Rune axe|good axe]]:|Look!}}<!--seen-->\n** '''Bob:''' Nice.\n** {{tact|previous}}\n"
                "* {{topt|Wares?}}\n** '''Bob:''' None.\n** {{tact|end}}\n")
        bye, look, wares = rows = dialogue.criteria("Bob", text, "day")
        for r in rows:
            self.assertNotIn("good axe", str([s.get("expect") for s in r["steps"]]))
        menus = [[s["expect"]["options"] for s in r["steps"] if "options" in s.get("expect", {})] for r in rows]
        without = [{"option": 1, "text": "Bye."}, {"text": "Wares?"}]   # its number is 2 or 3: the account's state says
        held = [{"option": 1, "text": "Bye."}, {"option": 2, "text": "Look!"}, {"option": 3, "text": "Wares?"}]
        self.assertEqual(menus, [[without], [held, without], [without]])
        self.assertEqual([s["arguments"]["option"] for r in rows for s in r["steps"] if s["tool"] == "select_option"], [1, 2, 2])
        self.assertIn("where 'Look!' is shown (If the player has a good axe)", look["text"])
        self.assertNotIn("not shown", look["text"])   # the menu it returns to is read, whatever it holds then
        self.assertIn("where 'Look!' is not shown (If the player has a good axe)", bye["text"])
        self.assertEqual(dialogue.stops(text), (3, {"state": 3}))
        for form in ("{{Topt|Look!|cond=If rich:}}", "{{topt|cond|If rich:|Look!}}", "{{topt|cond=|If rich:|Look!}}", "{{topt|cont=If rich:|Look!}}", "{{topt|Look!}} {{Colour|blue|If rich:}}"):
            self.assertEqual(dialogue.option(form), ("Look!", "If rich:"))
        for form in ("{{topt|quest=no|Look!}}", "{{topt|[[Axe|Look!]]}}"):
            self.assertEqual(dialogue.option(form), ("Look!", ""))

    def test_a_placeholder_is_not_said_and_what_surrounds_it_is_in_order(self):
        text = ("==Standard dialogue==\n* '''Bob:''' Run! [player name] grab a [[Axe|good axe]], [man/woman]!\n* '''Player:''' [number]\n* {{tbox|pic=Coins.png|Bob hands you [x] coins{{sic}}.}}{{^|seen}}\n"
                "* {{topt|Thanks, [sir/madam]}}\n** {{tact|end}}\n")
        line, number, box, menu = [s["expect"] for s in dialogue.criteria("Bob", text, "day")[0]["steps"] if "expect" in s][:4]
        self.assertEqual(line, {"type": "npc", "speaker": "Bob", "text": ["Run!", "grab a good axe,", "!"]})
        self.assertEqual(number, {"type": "player", "text": ""})
        self.assertEqual(box, {"text": ["Bob hands you", "coins."]})
        self.assertEqual(menu["options"], [{"option": 1, "text": "Thanks,"}])
        said = {"type": "npc", "speaker": "Bob", "text": "Run! Zed grab a<br>good axe, man!"}
        self.assertEqual(verify.differs(line, said), "")
        self.assertIn("without", verify.differs(line, {**said, "text": "grab a good axe, man! Run!"}))
        self.assertEqual(dialogue.stops(text), (1, {}))

    def test_an_only_section_named_for_a_state_is_a_runs(self):
        text = "==After Sheep Shearer==\n* '''Fred:''' What are you doing on my land?\n* {{tact|end}}\n"
        self.assertEqual(dialogue.stops(text), (1, {"state": 1}))
        for heading in ("==Standard dialogue<!--Before the quest-->==\n", "==Dialogue==\n", ""):
            self.assertEqual(dialogue.stops(heading + text.split("\n", 1)[1]), (1, {}))

    def test_two_ways_of_one_name_have_each_their_own_id(self):
        long = "x" * 70
        text = "==Standard dialogue==\n* {{topt|L a}}\n** '''G:''' One.\n** {{tact|end}}\n* {{topt|L b}}\n** '''G:''' Two.\n** {{tact|end}}\n".replace("L", long)
        ids = [r["id"] for r in dialogue.criteria("G", text, "day")]
        self.assertEqual(len(set(ids)), 2)

    def test_a_section_the_transcript_lacks_is_refused_with_those_it_has(self):
        with self.assertRaises(SystemExit) as e:
            dialogue.criteria("Bob", TEXT, "d", only=["After"])
        self.assertIn("it has: Standard dialogue/Before the quest", str(e.exception))

    def test_a_numbered_previous_straight_under_an_option_is_followed_only_where_one_count_fits(self):
        def last(tact, said=""):
            text = f"""==Talk==
* {{{{topt|Pits}}}}
** {{{{topt|Pointers}}}}
*** {{{{topt|Ask more}}}}
{said}**** {{{{tact|{tact}}}}}
* {{{{topt|Bye}}}}
** {{{{tact|end}}}}
"""
            return dialogue.criteria("Bob", text, "d")[0]
        first = {"type": "options", "options": [{"option": 1, "text": "Pits"}, {"option": 2, "text": "Bye"}]}
        two = last("previous2")   # the menu of Pointers with the one picked on counted, the first without: the page does not say
        self.assertEqual(two["then"], "previous2")
        self.assertIn("then: previous2 (add the step that reads it)", two["text"])
        self.assertEqual(two["steps"][-1]["tool"], "wait_for")   # nothing expected of it
        three = last("previous3")   # three menus are open: only counting the one picked on finds a third
        self.assertNotIn("then", three)
        self.assertEqual(three["steps"][-1]["expect"], first)
        said = last("previous2", "**** '''Bob:''' Well?\n")   # after a line, the style guide's count
        self.assertNotIn("then", said)
        self.assertEqual(said["steps"][-1]["expect"], {"type": "options", "options": [{"option": 1, "text": "Pointers"}]})

    def test_same_as_above_after_a_line_whose_one_other_place_says_the_same_is_a_runs(self):
        seal = "* {{topt|Yes.}}\n** '''Seren:''' Here is what you seek:\n** {{tact|above}}\n** '''Seren:''' So it ends.\n** {{tact|end}}\n"
        text = "==First==\n* '''Seren:''' Again?\n" + seal + "==Second==\n* '''Seren:''' Again?\n" + seal
        self.assertEqual([r["then"] for r in dialogue.criteria("Seren", text, "d")], ["above", "above"])
        self.assertEqual(len(dialogue.sections(text)["Second"]), 6)   # the page's own rows, none taken

    def test_a_menu_that_leads_back_into_itself_is_taken_once(self):
        text = """==Talk==
* {{topt|Who?}}
** '''Bob:''' Bob.
** {{topt|Why?}}
*** {{tact|below}}
* {{topt|Why?}}
** '''Bob:''' Because.
** {{topt|Who?}}
*** {{tact|above}}
"""
        rows = {r["id"]: r for r in dialogue.criteria("Bob", text, "d")}
        way = rows["talk-who-why-who-why"]   # Who? leads to Why?, that to Who?, and its Why? is where it began
        self.assertEqual([s["expect"]["text"] for s in way["steps"] if "text" in s.get("expect", {})], ["Bob.", "Because.", "Bob."])
        self.assertEqual(way["then"], "below")

    def test_same_as_in_a_branch_taken_is_looked_up_from_where_the_page_says_it(self):
        text = """==Boats==
* {{topt|Yes}}
** '''Bob:''' Aboard!
** {{tact|end}}
* {{topt|Sail?}}
** {{topt|Yes}}
*** {{tact|above}}
* {{topt|Lost it?}}
** {{topt|Yes}}
*** '''Bob:''' A shame.
*** {{tact|end}}
* {{topt|Again?}}
** {{topt|Sail?}}
*** {{tact|above}}
"""
        again = next(r for r in dialogue.criteria("Bob", text, "d") if r["id"] == "boats-again-sail-yes")
        self.assertEqual(again["steps"][-2]["expect"]["text"], "Aboard!")   # not the Yes nearest to the copy

    def test_a_branch_taken_that_is_empty_takes_nothing_of_the_next_section(self):
        text = "==One==\n* {{topt|Bye}}\n==Two==\n** '''Bob:''' Elsewhere.\n* {{topt|Bye}}\n** {{tact|above}}\n"
        self.assertEqual([r[1] for r in dialogue.sections(text)["Two"]], ["line", "option"])


if __name__ == "__main__":
    unittest.main()
