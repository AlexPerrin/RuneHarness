"""One change through the whole loop by the real commands, and what each fact makes the next step."""
import contextlib
import io
import json
import os
import re
import sys
import unittest
from unittest import mock

import yaml

from tests.sandbox import ROOT, Sandbox, sh

TALK = [{"id": "talk", "text": "it says so", "source": "Transcript:Doomsayer", "on": ["desktop"],
         "steps": [{"tool": "interact_npc", "arguments": {"npcName": "Doomsayer", "option": "Talk-to"}},
                   {"tool": "wait_for", "arguments": {"condition": "dialogue"}},
                   {"tool": "get_dialogue", "arguments": {}, "expect": {"open": True, "text": "Dooooom!"}}]},
        {"id": "judged", "text": "it reads well", "source": "Doomsayer", "judged": "taste"}]


class Loop(Sandbox):
    def test_from_definition_to_the_test_server(self):
        self.change("doom", criteria=False)
        self.assertIn('Agent(dev, "hd show doom code") doom server P2 runs 0 no criteria: they come first', self.next("doom"))
        self.assertIn("none agreed yet", self.hd("show", "doom", "code"))
        (self.d / "changes/doom/criteria.json").write_text(json.dumps(TALK))
        self.assertIn("no agreed criteria", self.hd("ready", "doom", ok=1))
        self.assertEqual(self.hd("criteria", "doom").strip(), "doom: criteria (1 replayed, 0 of paths, 1 judged)")
        self.assertIn('Agent(dev, "hd show doom code") doom server P2 runs 0 no code', self.next("doom"))
        head = self.commit("doom", doom_txt="Dooooom!\n")
        self.assertIn("is not marked ready", self.next("doom"))
        self.assertIn("checked", self.land("doom", "--check"))
        self.assertEqual(self.hd("ready", "doom").strip(), f"doom: ready {head}")
        self.assertIn('Agent(qa, "hd show doom judge")', self.next("doom"))
        brief = self.hd("show", "doom", "judge")
        self.assertRegex(brief, r"## checked\ntree [0-9a-f]{40}: check passed, replay passed")   # the judge runs neither
        self.assertIn("## your run (harness/brief/judge.md)", brief)
        for run in (brief, self.hd("show", "doom", "code")):   # neither run searches the disk for its sources
            self.assertIn("re/ref/rsprox/txt/", run)
            self.assertIn("state/clientscripts/live/", run)
        self.assertEqual(self.judge("doom").strip(), "doom: PASS")
        self.assertIn("land.py doom", self.next("doom"))
        self.land("doom")
        self.assertEqual(self.next("doom"), "")   # done
        self.assertEqual(self.at_live("doom.txt"), "Dooooom!")
        self.assertEqual((self.d / "running").read_text().strip(), self.live())
        self.assertEqual(self.git("server", "ls-remote", "fork", "refs/hd/*"), "")   # the marks never left

    def test_what_done_means_is_frozen_before_the_code_in_a_form_a_program_decides(self):
        self.change("x", criteria=False)
        f = self.d / "changes/x/criteria.json"
        self.assertIn("not empty", self.hd("criteria", "x", ok=1))
        f.write_text(json.dumps([{"id": "nice", "text": "it reads well", "source": "the user"}]))
        self.assertIn("nice: a criterion carries `steps` a client replays or `paths` the landing holds", self.hd("criteria", "x", ok=1))
        f.write_text(json.dumps([{**TALK[0], "steps": [{"tool": "wait_for", "arguments": {"condition": "dialogue", "textContains": "never said"}}]}]))
        self.assertIn("step 1: wait_for dialogue does not read textContains", self.hd("criteria", "x", ok=1))
        f.write_text(json.dumps([{**TALK[0], "steps": [{"tool": "interact_npc", "arguments": {"option": "Talk-to"}}]}]))
        self.assertIn("step 1: interact_npc needs npcName", self.hd("criteria", "x", ok=1))
        self.assertIn("no criteria: they come first", self.next("x"))   # refused, nothing is agreed
        f.write_text(json.dumps(TALK[:1]))
        self.assertNotIn("then: ", self.hd("criteria", "x", "--paths", "a*.txt"))
        self.assertIn("no code", self.next("x"))
        self.assertEqual([x["id"] for x in json.loads(f.read_text())], ["talk", "scope"])
        self.change("late", criteria=False)
        self.commit("late", a_txt="1\n")
        (self.d / "changes/late/criteria.json").write_text(json.dumps(TALK[:1]))
        self.assertIn("already holds code", self.hd("criteria", "late", ok=1))

    def test_a_client_change_freezes_a_scenario_of_what_it_adds_and_the_client_it_built_must_have_it(self):
        adds = [{**TALK[0], "steps": [{"tool": "get_dialogue", "arguments": {"page": 1}, "expect": {"open": True}}]}]
        self.cfg["repos"]["client"]["built"] = ["built.out"]
        (self.d / "hd.yaml").write_text(json.dumps(self.cfg))
        for slug, track in ("app", "client"), ("doom", "server"):
            self.change(slug, track, criteria=False)
            (self.d / f"changes/{slug}/criteria.json").write_text(json.dumps(adds))
        self.assertIn("step 1: get_dialogue does not read page", self.hd("criteria", "doom", ok=1))
        self.assertIn("app talk@desktop: step 1: get_dialogue does not read page", self.hd("criteria", "app"))
        self.commit("app", "client", a_txt="1\n")
        self.assertIn("step 1: get_dialogue does not read page", self.land("app", "--check", ok=1))   # not added after all, or misspelt
        devtools = self.d / "devtools.py"
        devtools.write_text(devtools.read_text().replace('"get_dialogue": []', '"get_dialogue": ["page"]'))
        self.land("app", "--check")

    def test_criteria_are_frozen_again_until_the_branch_holds_code(self):
        self.change("x", criteria=False)
        f = self.d / "changes/x/criteria.json"
        frozen = lambda: [r["id"] for r in json.loads(sh(self.d, "git", "show", "HEAD:changes/x/criteria.json", env=self.env))]
        f.write_text(json.dumps(TALK[:1]))
        self.hd("criteria", "x", "--paths", "a*.txt")   # too early: the list was not whole
        scope = {"id": "scope", "text": "these alone", "source": "the definition", "paths": ["b*.txt"]}
        rows = [scope, TALK[1]]
        f.write_text(json.dumps(rows, indent=1) + "\n")
        self.hd("define", "server")
        self.hd("unit", "x", "talk:four")   # it commits the folder, the edited list with it
        self.hd("criteria", "x")
        self.assertEqual(frozen(), ["scope", "judged"])   # `talk` is gone, `judged` is there
        self.hd("ask", "x", "?", "--option", "a:and more:add more", "--option", "w:not that:waive judged")   # what was frozen last is what stands
        self.hd("answer", "x", "a")
        self.hd("ask", "x", "?", "--option", "w:not that:waive judged")
        self.hd("answer", "x", "w")
        more = json.loads(f.read_text())[-1]
        for undone, row in (([scope], "more"), ([scope, more, TALK[1]], "judged"), ([scope, {**more, "text": "less"}], "more")):
            f.write_text(json.dumps(undone))
            self.assertIn(f"{row} is as an answer left it", self.hd("criteria", "x", ok=1))
        f.write_text(json.dumps([{**scope, "paths": ["*.txt"]}, more]))
        self.hd("criteria", "x")   # what no answer decided is still the dev's
        self.commit("x", a_txt="1\n")
        self.hd("ready", "x")
        self.judge("x", rows=[{"id": "more", "ok": True, "note": ""}])
        f.write_text(json.dumps([more]))
        self.assertIn("already holds code: one changes only by an answer", self.hd("criteria", "x", ok=1))
        self.assertIn("criterion scope is not as it was frozen", self.hd("ready", "x", ok=1))
        self.assertEqual(frozen(), ["scope", "more"])

    def test_a_deps_code_is_not_the_changes_own(self):
        for dep, files in (("a", {"code_txt": "a\ntwo\nthree\n"}), ("b", {"code_txt": "b\ntwo\nthree\n"}), ("c", {"c_txt": "1\n"}), ("d", {"d_txt": "1\n"})):
            self.change(dep)
            self.commit(dep, **files)
        self.change("stray")
        self.commit("stray", s_txt="1\n")
        self.change("x", criteria=False, deps=["a", "b", "c", "d"])
        (self.d / "changes/x/criteria.json").write_text(json.dumps(TALK[:1]))
        w = self.d / "server/.worktrees/x"
        self.git("server", "worktree", "add", "-q", "-b", "dev/x", w, "dev/a")
        git = lambda *args: sh(w, "git", *args, env=self.env)
        frozen = lambda: self.assertIn("x: criteria", self.hd("criteria", "x"))
        def refused():
            self.assertIn("already holds code", self.hd("criteria", "x", ok=1))
            git("reset", "-q", "--hard", clean)
            self.assertIn("already holds code", self.hd("criteria", "x", ok=1))   # undone is not never written
            (self.d / "server/.git/logs/refs/heads/dev/x").write_text("")   # as if it never was, for the next case
        frozen()
        with self.assertRaises(AssertionError):
            git("merge", "-q", "dev/b")
        (w / "code.txt").write_text("a and b\ntwo\nthree\n")
        git("commit", "-qam", "both")
        frozen()   # a conflict resolved
        clean = git("rev-parse", "HEAD")
        git("merge", "-q", "dev/c", "dev/d")
        frozen()   # three at once
        (w / "own.txt").write_text("1\n")
        git("add", ".")
        git("commit", "-q", "--amend", "--no-edit")
        refused()
        git("merge", "-q", "--no-ff", "--no-commit", "dev/c")
        (w / "own.txt").write_text("1\n")
        git("add", ".")
        git("commit", "-qm", "a merge with an edit")
        refused()
        git("merge", "-q", "--no-ff", "-m", "no dep of it", "dev/stray")
        refused()
        self.commit("x", own_txt="1\n")
        refused()
        self.hd("ready", "a")
        self.git("server", "worktree", "remove", "--force", self.d / "server/.worktrees/a")
        self.git("server", "branch", "-qD", "dev/a")   # as the sweep leaves a landed dep
        frozen()

    def test_a_landed_changes_code_is_not_the_changes_own_and_its_own_is_named_whatever_is_done_to_the_branch(self):
        for slug in ("landed", "later"):
            self.passed(slug, **{f"{slug}_txt": "1\n"})
            self.land(slug)
        self.change("x", criteria=False)
        (self.d / "changes/x/criteria.json").write_text(json.dumps(TALK[:1]))
        w = self.d / "server/.worktrees/x"
        self.git("server", "worktree", "add", "-q", "-b", "dev/x", w, self.live())
        git = lambda *args: sh(w, "git", *args, env=self.env)
        self.assertIn("x: criteria", self.hd("criteria", "x"))   # no dep is named
        self.change("y", criteria=False, deps=["landed"])
        (self.d / "changes/y/criteria.json").write_text(json.dumps(TALK[:1]))
        self.git("server", "worktree", "add", "-q", "-b", "dev/y", self.d / "server/.worktrees/y", self.git("server", "rev-parse", "refs/hd/landed/ready^{commit}"))
        w = self.d / "server/.worktrees/y"
        def refused():
            said = self.hd("criteria", "y", ok=1)
            self.assertIn("already holds code: what done means is written from the sources before it", said)
            self.assertIn(f"\n  {own} feat: y", said)
            self.assertNotIn("feat: landed", said)
        self.commit("y", own_txt="1\n")
        own = git("rev-parse", "--short", "HEAD")
        refused()   # on a landed change's commit
        f = self.d / "changes/y/change.md"
        f.write_text(f.read_text().replace("- landed\n", "- landed\n- later\n"))
        self.assertIn("- later", f.read_text())
        refused()   # a dep named later
        git("rebase", "-q", self.live())
        own = git("rev-parse", "--short", "HEAD")
        refused()   # rebased onto live
        git("reset", "-q", "--hard", self.live())
        refused()   # reset to where it holds none

    def test_a_landed_changes_criteria_are_not_frozen_again(self):
        self.passed("x", "client", a_txt="1\n")
        self.land("x")
        self.git("client", "fetch", "-q", "origin")
        self.assertEqual(self.git("client", "rev-list", "--count", "refs/remotes/origin/main..client/x"), "0")   # its branch is no longer ahead of its base
        self.assertIn("x is live: new scope is a new change", self.hd("criteria", "x", ok=1))

    def test_a_dialogue_is_filed_with_its_criteria_and_no_run_writes_any(self):
        b = "'" * 3
        (self.d / "wiki").write_text(f"==Standard dialogue==\n* {b}Doomsayer:{b} Dooooom!\n* {b}Player:{b} Where?\n* {{{{tact|end}}}}\n")
        self.hd("define", "server")
        self.assertIn("definition has no unit talk:won", self.hd("new", "typo", "--track", "server", "--title", "t", "--unit", "talk:won", ok=1))
        self.hd("new", "absent", "--track", "server", "--title", "feat: four", "--unit", "dialogue:Absent", "--wikitext", self.d / "wiki", "--at", "1,1,0")
        self.assertIn('Agent(dev, "hd show absent code")', self.next("absent"))   # the code does not hold it: built with no replay first
        self.hd("new", "doom", "--track", "server", "--title", "feat: the Doomsayer talks", "--unit", "dialogue:Doomsayer", "--wikitext", self.d / "wiki", "--at", "3232,3232,0", "--paths", "doom*.txt")
        rows = json.loads((self.d / "changes/doom/criteria.json").read_text())
        self.assertEqual([x["id"] for x in rows], ["standard-dialogue", "scope"])
        self.assertEqual(rows[1]["paths"], ["doom*.txt"])   # live places it
        (self.d / "wiki-shop").write_text(f"==Standard dialogue==\n* {b}Doomsayer:{b} Dooooom!\n* {{{{tact|opens=Doom Wares}}}}\n")
        (self.d / "stock").write_text("{{StoreLine|name=Bronze dagger|stock=10}}\n{{StoreLine|name=Cabbage|stock=3}}\n")
        units = self.d / "changes/definition/server.json"
        units.write_text(json.dumps(json.loads(units.read_text()) + [{"id": f"shop:{who} Wares", "kind": "shop", "source": "wiki", "symbols": [], "npc": npc} for who, npc in (("Doom", "Doomsayer"), ("Gloom", "Gloomsayer"))]))
        self.hd("new", "wares", "--track", "server", "--title", "feat: doom and wares", "--unit", "dialogue:Doomsayer", "--wikitext", self.d / "wiki-shop", "--shoptext", self.d / "stock")
        self.assertNotIn("hold", (self.d / "changes/wares/change.md").read_text())
        log = sh(self.d / "changes", "git", "log", "--format=%s", "--", "wares", env=self.env).split("\n")
        self.assertEqual(log[-1], "wares: filed")   # held from its first commit until its criteria are there: no list between offers a run
        self.assertIn("hold: 'being filed", sh(self.d / "changes", "git", "show", "HEAD~2:./wares/change.md", env=self.env))
        row = json.loads((self.d / "changes/wares/criteria.json").read_text())[0]
        self.assertEqual([s["tool"] for s in row["steps"][-4:]], ["continue_dialogue", "wait_for", "list_shop", "search_interfaces"])   # the way opens the npc's shop: its stock and title are read
        self.assertEqual(row["steps"][-2]["expect"], {"items": [{"name": "Bronze dagger", "stockQuantity": 10}, {"name": "Cabbage", "stockQuantity": 3}]})
        self.assertIn("then: Doom Wares opens with 2 items", row["text"])
        self.assertIn("- shop:Doom Wares", (self.d / "changes/wares/change.md").read_text())   # and the shop is made true with the dialogue
        (self.d / "wiki-shop").write_text((self.d / "wiki-shop").read_text().replace("Doom Wares", "Gloom Wares"))   # an editor's slip: another npc's shop
        self.hd("new", "slip", "--track", "server", "--title", "feat: doom", "--unit", "dialogue:Doomsayer", "--wikitext", self.d / "wiki-shop", "--shoptext", self.d / "stock")
        row = json.loads((self.d / "changes/slip/criteria.json").read_text())[0]
        self.assertNotIn("list_shop", [s["tool"] for s in row["steps"]])
        self.assertIn("names Gloomsayer as its owner, not Doomsayer", row["text"])
        self.assertNotIn("shop:", (self.d / "changes/slip/change.md").read_text())
        self.assertIn("slip does not name shop:Doom Wares; it names: dialogue:Doomsayer", self.hd("unit", "slip", "shop:Doom Wares", "--off", ok=1))
        self.hd("unit", "slip", "shop:Gloom Wares")
        self.hd("unit", "slip", "shop:Gloom Wares", "--off")
        self.assertIn("units:\n- dialogue:Doomsayer\n---", (self.d / "changes/slip/change.md").read_text())
        self.assertIn("no spawn of live shows where Absent stands: --at", self.hd("new", "lost", "--track", "server", "--title", "feat: four", "--unit", "dialogue:Absent", "--wikitext", self.d / "wiki", ok=1))
        self.assertFalse((self.d / "changes/lost").exists())
        self.hd("new", "nowhere", "--track", "server", "--title", "feat: four", "--unit", "dialogue:Absent", "--wikitext", self.d / "wiki", "--paths", "four*.txt", "--at", "5,6,0")
        scope = json.loads((self.d / "changes/nowhere/criteria.json").read_text())[-1]
        self.assertEqual(scope["paths"], ["four*.txt", "spawns/*"])   # live places it nowhere: the change may
        self.assertIn("live places none of four", scope["text"])
        self.assertEqual([s["tool"] for s in rows[0]["steps"]], ["type_chat", "wait_for", "wait_for", "interact_npc", "wait_for", "get_dialogue", "continue_dialogue", "continue_dialogue"])
        self.assertEqual(rows[0]["steps"][0]["arguments"], {"text": "::tele 3232 3232 0"})
        self.assertTrue(rows[0]["generated"])
        self.assertIn("premise", self.next("doom"))   # the code holds its unit: no run before its scenarios are played on live
        self.assertNotIn("show doom", self.hd())

    def test_once_there_is_code_the_criteria_change_by_an_answer_alone_a_route_too(self):
        self.change("doom", criteria=False)
        f = self.d / "changes/doom/criteria.json"
        f.write_text(json.dumps(TALK))
        sh(self.d, "git", "add", "changes/doom", env=self.env)
        sh(self.d, "git", "commit", "-qm", "doom: criteria", env=self.env)
        self.commit("doom", doom_txt="Dooooom!\n")
        easier = json.loads(f.read_text())
        easier[0]["steps"][2]["expect"] = {"open": True}
        for bad in (easier, TALK[1:], [{k: v for k, v in TALK[0].items() if k != "steps"}, TALK[1]]):
            f.write_text(json.dumps(bad))
            self.assertIn("criterion talk is not as it was frozen", self.hd("ready", "doom", ok=1))
        routed = json.loads(json.dumps(TALK))
        routed[0]["steps"].insert(0, {"tool": "walk_to", "arguments": {"x": 1, "y": 2}})
        f.write_text(json.dumps(routed))
        (self.d / "p.json").write_text(json.dumps(routed[:1]))
        ask = ("ask", "doom", "a wall", "--option", "f:fix:correct", "--option", "k:keep", "--propose", self.d / "p.json")
        for refused in (self.hd("ready", "doom", ok=1), self.hd(*ask, ok=1), self.land("doom", "--check", ok=1)):
            self.assertIn("criterion talk is not as it was frozen", refused)
        back = re.search(r"git -C (\S+) checkout (\w+) -- (\S+)", refused)
        sh(self.d, "git", "-C", *back.groups()[:1], "checkout", back[2], "--", back[3], env=self.env)   # as it says
        self.assertEqual(json.loads(f.read_text()), TALK)
        for option, then in (("k", TALK), ("f", routed)):
            self.hd(*ask)
            f.write_text(json.dumps(easier))   # edited while it is asked: no answer takes it in
            self.hd("answer", "doom", option)
            self.assertEqual(json.loads(f.read_text()), then)
        self.assertIn("doom: ready", self.hd("ready", "doom"))

    def test_an_edit_after_the_mark_or_by_a_judge_does_not_land(self):
        self.change("x", criteria=[{"id": "scope", "text": "t", "source": "s", "paths": ["a.txt"]}])
        self.commit("x", a_txt="1\n")
        self.hd("ready", "x")
        self.assertIn("land.py x", self.next("x"))
        f = self.d / "changes/x/criteria.json"
        f.write_text(f.read_text().replace("a.txt", "*"))
        sh(self.d, "git", "commit", "-qm", "x: PASS", "--", "changes/x", env=self.env)   # as a judge's hand-back saves the folder
        self.assertIn("criterion scope is not as it was frozen", self.next("x"))
        self.assertIn("nothing landed", self.land("x", ok=1))

    def test_a_failing_verdict_lists_the_dev_and_a_new_mark_voids_it(self):
        self.change("x")
        self.commit("x", a_txt="1\n")
        self.hd("ready", "x")
        self.assertIn("FAIL", self.judge("x", ok=False))
        self.assertIn("run Agent(dev", self.next("x"))
        self.assertIn("failed at", self.next("x"))
        self.hd("ready", "x")   # the same commit again: the environment was fixed
        self.assertIn("Agent(qa", self.next("x"))
        self.judge("x")
        self.assertIn("land.py x", self.next("x"))
        self.commit("x", a_txt="2\n")
        self.assertIn("is not marked ready", self.next("x"))

    def test_edited_criteria_void_the_verdict(self):
        self.passed("x", a_txt="1\n")
        self.agree("x", [{"id": "other", "text": "t", "source": "s"}])
        self.assertIn("Agent(qa", self.next("x"))
        self.land("x", ok=1)

    def test_a_scenario_that_does_not_happen_refuses_the_landing(self):
        self.change("doom", criteria=TALK)
        self.commit("doom", a_txt="1\n")
        self.hd("ready", "doom")
        self.judge("doom")
        (self.d / "dialogue").write_text("Hello.")
        before = self.live()
        self.assertIn("FAIL verify/talk@desktop doom: step 3 get_dialogue: text is 'Hello.', without 'Dooooom!'", self.land("doom", ok=1))
        self.assertEqual(self.live(), before)
        self.assertIn("run Agent(dev", self.next("doom"))
        self.assertIn("verify/talk@desktop", self.hd("show", "doom"))

    def test_a_scenario_that_passed_on_a_tree_is_not_played_there_again_until_edited(self):
        played = lambda: len((self.d / "played").read_text().splitlines())
        self.change("doom", criteria=TALK)
        self.commit("doom", a_txt="1\n")
        self.land("doom", "--check")
        once = played()
        self.land("doom", "--check")
        self.assertEqual(played(), once)
        self.agree("doom", [{**TALK[0], "steps": TALK[0]["steps"][1:]}])
        self.land("doom", "--check")
        self.assertGreater(played(), once)

    def test_a_step_with_an_argument_its_tool_ignores_refuses_the_landing(self):
        blind = [{**TALK[0], "steps": [{"tool": "wait_for", "arguments": {"condition": "dialogue", "textContains": "never said"}}]}]
        self.change("doom", criteria=blind)
        self.commit("doom", a_txt="1\n")
        self.assertIn("step 1: wait_for dialogue does not read textContains", self.land("doom", "--check", ok=1))

    def test_a_repo_replays_on_what_its_own_command_brings_up_in_the_merged_tree(self):
        self.write_config(replay=f'ls > {self.d}/merged; echo "$HD_LIVE" >> {self.d}/merged; echo >> {self.d}/merged')
        self.change("doom", criteria=TALK)
        self.commit("doom", a_txt="1\n")
        self.hd("ready", "doom")
        self.judge("doom")
        before = self.live()
        self.land("doom")
        self.assertEqual((self.d / "merged").read_text().split(), ["a.txt", "built.out", "check", "code.txt", "handlers.txt", "spawns", "stack.lock", "symbols.txt", before, "doom"])

    def test_a_dependency_must_land_and_for_a_client_must_run(self):
        self.passed("srv", a_txt="1\n")
        self.change("app", track="client", deps=["srv"])
        self.assertIn("wait app client P2 runs 0 dep srv has not landed", self.next("app"))
        self.land("srv")
        self.assertIn("Agent(dev", self.next("app"))
        (self.d / "running").write_text("")
        self.assertIn("dep srv is not on the test server yet", self.next("app"))
        self.assertIn("deploy", self.hd())
        self.land("--deploy", "server")
        self.assertIn("Agent(dev", self.next("app"))
        self.assertNotIn("deploy", self.hd())
        (self.d / "running").write_text(f"{self.live()} on an older config\n")   # the same commit, given what the harness no longer writes
        self.assertIn(f"runs {self.live()[:9]} on an older config, live is {self.live()[:9]}", self.hd())
        self.assertIn("Agent(dev", self.next("app"))   # the server's change runs there all the same
        self.land("--deploy", "server")
        self.assertNotIn("deploy", self.hd())

    def test_an_open_question_waits_and_its_answer_applies(self):
        self.change("x")
        self.hd("ask", "x", "is it in scope?", "--option", "w:drop it:waive judged", "--option", "k:keep it", "--recommend", "w")
        self.assertIn("ask: is it in scope?", self.next("x"))
        self.hd("answer", "x", "w", "fine")
        self.assertIn("no criteria: they come first", self.next("x"))   # its one criterion is waived: none are left
        self.hd("ask", "x", "again?", "--option", "a:b:launch", ok=1)

    def test_an_open_question_is_listed_whatever_else_its_change_waits_for(self):
        import hd
        self.change("dep")
        for slug, kw in (("held", {}), ("waits", {"deps": ["dep"]}), ("part", {"feature": "feat/x"})):
            self.change(slug, **kw)
        self.hd("hold", "held", "not now")
        package = next(x.split()[1] for x in self.hd().splitlines() if "members not landed" in x)
        why = {"held": "held: not now", "waits": "dep dep has not landed", package: "members not landed: part"}
        start = f"import os, sys; sys.path.insert(0, {str(ROOT / 'harness')!r}); import store; [store.start_run(store.connect(), x, 'dev', 'code', os.getppid(), x) for x in sys.argv[1:]]"
        for live in (False, True):
            if live:
                sh(self.d, sys.executable, "-c", start, *why, env=self.env)
            with mock.patch.dict(os.environ, self.env), contextlib.redirect_stdout(io.StringIO()) as said:
                seen = hd.followed(set())
                for slug in why:
                    self.hd("ask", slug, f"which, {slug}?", "--option", "a:this", "--option", "b:that", "--recommend", "a")
                hd.followed(seen)
            for slug in why:
                line = next(x for x in said.getvalue().splitlines() if f"ask: which, {slug}?" in x)
                self.assertEqual("its run waits for the answer" in line, live)
                self.assertEqual([x for x in self.hd().splitlines() if f"which, {slug}?" in x], [line])
                self.hd("answer", slug, "a")
                self.assertIn(f"next: wait   {why[slug]}", self.hd("show", slug))   # what it waited for is still there

    def test_an_open_question_of_a_landed_change_is_listed_and_the_change_is_still_landed(self):
        import hd
        self.change("shut")
        self.change("doom", criteria=TALK, feature="feat/x")
        self.commit("doom", doom_txt="Dooooom!\n")
        self.hd("ready", "doom")
        self.judge("doom")
        self.land("doom")
        self.change("after", deps=["doom"])
        package = next(x for x in self.hd().splitlines() if "feat-x" in x)
        with mock.patch.dict(os.environ, self.env), contextlib.redirect_stdout(io.StringIO()) as said:
            seen = hd.followed(set())
            for slug in ("doom", "shut"):
                self.hd("ask", slug, f"which, {slug}?", "--option", "a:this", "--option", "b:that", "--recommend", "a")
            self.hd("close", "shut", "not wanted")
            hd.followed(seen)
        line = next(x for x in said.getvalue().splitlines() if "ask: which, doom?" in x)
        listed = self.hd().splitlines()
        self.assertEqual(listed.count(line), 1)
        self.assertNotIn("which, shut?", said.getvalue() + "\n".join(listed))
        self.assertIn(package, listed)   # its package waits for nothing more
        self.assertIn("no code", self.next("after"))   # the dep is met
        self.assertIn("live already", self.land("doom"))
        (self.d / "played").unlink()
        self.commit("up", up_txt="1\n")
        self.git("server", "push", "-q", "origin", "dev/up:main")
        self.git("server", "fetch", "-q", "origin")
        self.land("--from", "refs/remotes/origin/main", "--repo", "server")
        self.assertIn("Doomsayer", (self.d / "played").read_text())   # upstream main lands on the scenarios of what is live, its too
        self.hd("answer", "doom", "a")
        self.assertNotIn("which, doom?", self.hd())

    def test_ask_refuses_an_effect_its_answer_could_not_carry_out(self):
        self.change("x", feature="feat/x")
        self.change("other")
        package = "pr-feat-x-server"
        for slug, effect, why in (("x", "dep", "names no other change"), ("x", "dep nowhere", "names no other change"), ("x", "dep x", "names no other change"), ("x", f"dep {package}", "names no other change"),
                                  ("x", "waive talk", "no such criterion"), ("x", "accept-difference talk", "no such criterion"), ("x", "add", "names no id"), ("x", "correct", "--propose gives no criteria"),
                                  (package, "dep nowhere", "names no other change"), (package, "close", "hd close <feature>")):
            with self.subTest(slug=slug, effect=effect):
                self.assertIn(why, self.hd("ask", slug, "?", "--option", "k:keep", "--option", f"o:this:{effect}", ok=1))
                self.assertFalse((self.d / "changes" / slug / "ask.yaml").exists())
        for slug, effect in (("x", "dep other"), (package, "dep other"), (package, "waive claims"), ("x", "close")):   # and each it takes is carried out
            with self.subTest(slug=slug, effect=effect):
                self.hd("ask", slug, "?", "--option", f"o:this:{effect}")
                self.hd("answer", slug, "o")

    def test_an_options_text_keeps_its_colons_and_only_an_effect_ends_it(self):
        self.change("x")
        for wrong in ("a:b:launch", "a:use ::tele:launch", "a:b:clos it"):
            self.assertIn("no such effect", self.hd("ask", "x", "?", "--option", wrong, ok=1))
        self.assertIn("id:text", self.hd("ask", "x", "?", "--option", "a", ok=1))
        texts = ["a mobile, which cannot use ::tele", "::tele 3221 3219 0", "at 10:30", "one thing: another", "do not: close it", "see https://w/Transcript:Hans"]
        given = [a for i, t in enumerate(texts) for a in ("--option", f"o{i}:{t}", "--option", f"e{i}:{t}:waive judged")]
        self.hd("ask", "x", "which?", *given)
        self.assertEqual(yaml.safe_load((self.d / "changes/x/ask.yaml").read_text())[-1]["options"],
                         [o for i, t in enumerate(texts) for o in ({"id": f"o{i}", "text": t}, {"id": f"e{i}", "text": t, "effect": "waive judged"})])

    def test_a_judge_cannot_move_the_goal_and_a_missing_criterion_is_an_answered_question(self):
        self.change("x", criteria=False)
        f = self.d / "changes/x/criteria.json"
        f.write_text(json.dumps([{"id": "judged", "text": "it reads well", "source": "the user"}]))
        sh(self.d, "git", "add", "changes/x", env=self.env)
        sh(self.d, "git", "commit", "-qm", "x: criteria", env=self.env)
        self.commit("x", a_txt="1\n")
        self.hd("ready", "x")
        f.write_text(json.dumps([{"id": "judged", "text": "it reads well", "source": "the user"}, {"id": "more", "text": "and more", "source": "qa"}]))
        (self.d / "rows.json").write_text(json.dumps([{"id": "judged", "ok": True}, {"id": "more", "ok": False, "note": "missing"}]))
        self.assertIn("criterion more is not as it was frozen", self.hd("verdict", "x", self.d / "rows.json", ok=1))
        sh(self.d, "git", "checkout", "--", "changes/x/criteria.json", env=self.env)
        self.hd("ask", "x", "it also needs more", "--option", "a:and more:add more", "--option", "n:leave it", "--recommend", "a")
        self.hd("answer", "x", "a")
        self.assertEqual([c["id"] for c in json.loads(f.read_text())], ["judged", "more"])
        self.assertIn("FAIL", self.hd("verdict", "x", self.d / "rows.json"))

    def test_a_wrong_expectation_is_corrected_by_an_answer_and_its_asker_goes_on(self):
        self.change("x", criteria=False)
        f = self.d / "changes/x/criteria.json"
        was = {"id": "says", "text": "he greets", "source": "wiki", "on": ["admin"], "steps": [{"tool": "get_dialogue", "arguments": {}, "expect": {"text": "Helo"}}]}
        f.write_text(json.dumps([was]))
        sh(self.d, "git", "add", "changes/x", env=self.env)
        sh(self.d, "git", "commit", "-qm", "x: criteria", env=self.env)
        (self.d / "q.json").write_text('[{"id": "other"}]')
        (self.d / "p.json").write_text(json.dumps([{**was, "steps": [{**was["steps"][0], "expect": {"text": "Hello"}}]}]))
        self.assertIn("corrects a criterion that exists", self.hd("ask", "x", "?", "--option", "f:fix:correct", "--propose", self.d / "q.json", ok=1))
        self.assertIn("then: hd answered x", self.hd("ask", "x", "the wiki says Hello", "--option", "f:fix:correct", "--option", "k:keep", "--recommend", "f", "--propose", self.d / "p.json"))
        self.hd("answer", "x", "f")
        self.assertEqual(self.hd("answered", "x").strip(), "x: answered f")
        self.assertEqual(json.loads(f.read_text())[0]["steps"][0]["expect"], {"text": "Hello"})
        self.commit("x", a_txt="1\n")
        self.hd("ready", "x")
        self.hd("ask", "x", "may it differ?", "--option", "y:yes:accept-difference says", "--option", "n:no")
        self.assertIn("the user's to answer", self.hd("answered", "x"))

    def test_a_criterions_paths_are_all_the_change_may_touch(self):
        self.change("x", criteria=False)
        f = self.d / "changes/x/criteria.json"
        f.write_text(json.dumps([{"id": "scope", "text": "a.txt alone", "source": "the definition", "paths": ["a*.txt"]}, {"id": "judged", "text": "reads well", "source": "the user"}]))
        sh(self.d, "git", "add", "changes/x", env=self.env)
        sh(self.d, "git", "commit", "-qm", "x: criteria", env=self.env)
        self.commit("x", a_txt="1\n", b_txt="1\n")
        r = self.land("x", "--check", ok=1)
        self.assertIn("FAIL scope/path x: b.txt is outside", r)
        w = self.d / "server/.worktrees/x"
        sh(w, "git", "rm", "-q", "b.txt", env=self.env)
        sh(w, "git", "commit", "-qm", "no b", env=self.env)
        self.land("x", "--check")
        self.hd("ready", "x")
        (self.d / "rows.json").write_text(json.dumps([{"id": "judged", "ok": True}]))
        self.assertIn("PASS", self.hd("verdict", "x", self.d / "rows.json"))

    def test_a_change_with_nothing_judged_lands_on_its_check_and_scenarios_with_no_judge(self):
        self.write_config(replay="true")
        self.change("x", criteria=False)
        f = self.d / "changes/x/criteria.json"
        steps = [{"tool": "get_dialogue", "expect": {"text": "Hello"}}]
        f.write_text(json.dumps([{"id": "scope", "text": "a.txt alone", "source": "the definition", "paths": ["a.txt"]}, {"id": "says", "text": "he greets", "source": "wiki", "on": ["admin"], "steps": steps}]))
        sh(self.d, "git", "add", "changes/x", env=self.env)
        sh(self.d, "git", "commit", "-qm", "x: criteria", env=self.env)
        self.commit("x", a_txt="1\n")
        self.hd("ready", "x")
        self.assertIn("nothing to judge", self.next("x"))
        self.assertNotIn("Agent(qa", self.next("x"))
        self.land("x")
        self.assertEqual(self.next("x"), "")

    def test_passed_changes_of_a_repo_land_together_and_a_judge_is_due_before_new_criteria(self):
        self.write_config(replay="true")
        paths = lambda g: [{"id": "scope", "text": "its file", "source": "the definition", "paths": [g]}]
        for s in ("a", "b"):
            self.change(s, criteria=paths(f"{s}.txt"))
            self.commit(s, **{f"{s}_txt": "1\n"})
            self.hd("ready", s)
        self.assertIn("land.py a b   ready at", self.hd())
        self.land("a", "b")
        self.assertEqual([self.at_live("a.txt").strip(), self.at_live("b.txt").strip(), self.next("a"), self.next("b")], ["1", "1", "", ""])
        self.assertEqual(re.findall(r"^Change: (\w+)$", sh(self.d / "server-fork.git", "git", "log", "--first-parent", "-2", "--format=%B", "staging", env=self.env), re.M), ["b", "a"])
        at = self.live()
        self.land("a", "b")
        self.land("a")
        self.assertEqual(self.live(), at)   # asked again, a landing adds nothing
        self.change("new", criteria=False)
        self.change("old")
        self.commit("old", c_txt="1\n")
        self.hd("ready", "old")
        lines = [l for l in self.hd().splitlines() if l.startswith("run")]
        self.assertIn("hd show old judge", lines[0])
        self.assertIn("hd show new code", lines[1])

    def test_the_follower_sweeps_at_its_start_and_for_a_stall_and_never_by_the_clock(self):
        import hd
        with mock.patch.object(hd, "followed", return_value=set()), mock.patch.object(hd.store, "sweep") as sweep, mock.patch.object(hd.subprocess, "run") as run, \
                mock.patch.object(hd.room, "stalled", side_effect=[False, False, True, False]), mock.patch.object(hd.time, "sleep", side_effect=[None, None, None, KeyboardInterrupt]):
            self.assertRaises(KeyboardInterrupt, hd.follow)
        sweep.assert_called_once_with()
        self.assertEqual(["stalled"], [c.args[0][-1] for c in run.call_args_list])

    def test_the_follower_outlives_a_deploy_of_the_harness_that_changes_its_config(self):
        import hd
        self.change("x")
        with mock.patch.dict(os.environ, self.env), contextlib.redirect_stdout(io.StringIO()) as said:
            seen = hd.followed(set())
            self.assertEqual(seen, hd.followed(seen))
            good = (self.d / "hd.yaml").read_text()
            (self.d / "hd.yaml").write_text(good.replace('"drives"', '"unheard_of": 1, "drives"', 1).replace('"path": "server"', '"path": "server", "unheard_of": 1', 1))
            broken = hd.followed(seen)
            (self.d / "hd.yaml").write_text(good)
            self.assertEqual(seen, hd.followed(broken))
        out = said.getvalue().splitlines()
        self.assertEqual(len(out), len(set(out)))   # nothing is said twice
        self.assertEqual(1, sum(x.startswith("fault    hd: ") for x in out))

    def test_a_refused_batch_splits_off_the_change_it_names_and_the_rest_still_land_on_one_check(self):
        self.write_config(replay="true")
        for s, files in (("a", {"a_txt": "1\n"}), ("b", {"a_txt": "2\n"}), ("c", {"c_txt": "1\n"}), ("d", {"d_txt": "1\n"})):
            self.passed(s, **files)
        said = self.land("a", "b", "c", "d")
        self.assertIn("4 together refused, 3 land first, then b:\nFAIL land/conflict a.txt", said)
        self.assertEqual([self.at_live(f"{f}.txt").strip() for f in "acd"], ["1", "1", "1"])
        checks = [x for x in map(json.loads, (self.d / "state/steps.jsonl").read_text().splitlines()) if x["step"] == "check" and x["name"].startswith("land-")]
        self.assertEqual(len(checks), 1)   # a, c and d on one check; b's conflict with live is its dev's, before any
        self.assertIn("Agent(dev", self.next("b"))
        for s in "efgh":   # a check names no change: half after half, down to the one
            self.passed(s, **({"BAD": "1\n"} if s == "g" else {f"{s}_txt": "1\n"}))
        self.land("e", "f", "g", "h")
        self.assertEqual([self.at_live(f"{f}.txt").strip() for f in "efh"], ["1", "1", "1"])
        self.assertIn("Agent(dev", self.next("g"))

    def test_scenarios_that_pass_on_live_with_no_code_leave_nothing_to_build_and_a_brief_ends_with_its_tracks_rules(self):
        self.hd("define", "server")
        self.change("talk", criteria=TALK[:1], unit="talk:one")
        brief = self.hd("show", "talk", "code")
        self.assertLess(brief.index("## the rules of the track (tracks/fork/track.md)"), brief.index("## your run (harness/brief/code.md)"))
        self.assertIn("premise ", self.next("talk"))
        self.assertIn("land.py talk --premise", self.next("talk"))
        (self.d / "dialogue").write_text(TALK[0]["steps"][-1]["expect"]["text"])   # live says it already
        self.assertIn("nothing to build", self.land("talk", "--premise"))
        self.assertIn("pass on live", self.next("talk"))
        (self.d / "dialogue").write_text("Hello.")
        (self.d / "changes/talk/criteria.json").write_text(json.dumps([{**TALK[0], "text": "again"}, {**TALK[0], "id": "second"}]))
        (self.d / "played").unlink()
        self.assertIn("something to build", self.land("talk", "--premise"))
        self.assertEqual(len((self.d / "played").read_text().splitlines()), 3)   # the first refused scenario's steps: the second is not played
        self.assertIn("Agent(dev", self.next("talk"))

    def test_the_definition_of_done_is_the_harnesss_own_and_progress_is_how_much_of_it_runs(self):
        self.assertIn("definition has no unit talk:one", self.hd("new", "early", "--track", "server", "--title", "t", "--unit", "talk:one", ok=1))
        said = self.hd("define", "server")
        self.assertIn("server: 5 units, 5 new, 0 revised", said)
        self.assertIn("server: 5 of 6 generated scenarios are whole, 2 units wholly; a run completes: receives 1", said)
        todo = self.hd("progress", "server", "--todo")
        self.assertTrue(todo.startswith("dialogue:Absent  wiki Transcript:Absent  1 scenarios, whole\n"))   # those a run adds no step to come first
        self.assertIn("talk:one  wiki One  4 scenarios, receives 1 for a run\n", todo)
        gaps = self.hd("progress", "server", "--gaps")   # what stands between each undone unit and done, from the definition and the code
        self.assertIn("measure", gaps)   # dialogue:Doomsayer: live's code handles `one:op1`, its scenarios are whole and a recording places it
        self.assertIn("place", gaps)     # dialogue:Absent: whole, in no code, and nothing says where it stands
        self.assertIn("source", gaps)    # the units no generator writes
        self.assertEqual(self.hd("progress", "server", "--todo", "measure").split()[0], "dialogue:Doomsayer")
        self.assertIn("server: 5 units, 0 new, 0 revised", self.hd("define", "server"))   # the same sources: nothing moves
        self.assertEqual(self.hd("progress"), "server  0/5  0.00%   dialogue 0/2  quest 0/1  talk 0/2\n")
        self.assertIn("no unit quest:y to be a part of", self.hd("define", "server", "--unit", "quest:y/kill", "--kind", "step", "--source", "recording 12", "--of", "quest:y", ok=1))
        self.hd("define", "server", "--unit", "quest:x/start", "--kind", "step", "--source", "recording 12", "--symbol", "one", "--of", "quest:x")
        self.assertEqual(self.hd("progress"), "server  0/5  0.00%   dialogue 0/2  step 0/1  talk 0/2\n")   # a finer unit stands for the coarse one it is part of
        said = TALK[0]["steps"][-1]["expect"]["text"]
        for slug, unit in (("there", "talk:one"), ("absent", "talk:four")):
            self.hd("new", slug, "--track", "server", "--title", "feat: " + slug, "--unit", unit)
            self.agree(slug, [{**TALK[0], "generated": True}])
        self.assertIn("land.py there --premise", self.next("there"))   # live's code names its symbol: is what is there what is asked?
        self.assertIn('Agent(dev, "hd show absent code")', self.next("absent"))   # it does not: built, with no replay first
        (self.d / "dialogue").write_text(said)
        self.land("there", "--premise")
        self.assertEqual(self.hd("progress"), "server  1/5  20.00%   dialogue 0/2  step 0/1  talk 1/2\n")   # live already did it: done with no run
        self.commit("absent", a_txt="1\n")
        self.hd("ready", "absent")
        self.land("absent")
        self.assertEqual(self.hd("progress"), "server  2/5  40.00%   dialogue 0/2  step 0/1  talk 2/2\n")
        self.assertEqual(self.hd("progress", "server", "--todo").splitlines()[-1], "quest:x/start  recording 12")
        (self.d / "sources").write_text("\n".join(l for l in (self.d / "sources").read_text().splitlines() if "Absent" not in l and "talk:four" not in l))
        self.assertIn("server: 5 units, 0 new, 0 revised, 1 no longer shown by the sources", self.hd("define", "server"))   # a change names talk:four, an analysis added the step: kept
        self.assertIn("definition has no unit talk:won", self.hd("unit", "absent", "talk:won", ok=1))
        self.change("before", criteria=[{"id": "scope", "text": "t", "source": "s", "paths": ["b.txt"]}])   # filed with no unit, then live
        self.commit("before", b_txt="1\n")
        self.hd("ready", "before")
        self.land("before")
        self.hd("unit", "before", "dialogue:Doomsayer")
        (self.d / "rec").mkdir()   # a recording of the official game: each option a player used is a unit
        (self.d / "rec/12.txt").write_text("[5]\n    [opnpc3_v1] npc=(index=2549, id=banker1_west (1633), coord=(3163, 3489, 0))\n    [oploc1_v2] id=door_a (27), coord=(1, 2, 0)\n")
        (self.d / "rec/12.fc-filters.txt").write_text("    [opnpc3_v2] npc=(index=9, id=banker1_west (1633), coord=(1, 1, 0))\n")   # the same recording decoded again
        (self.d / "rec/40.txt").write_text("    [opnpc3_v2] npc=(index=9, id=banker1_west (1633), coord=(1, 1, 0))\n")
        import os, sys
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "stack"))
        import define
        self.assertIn("server  3/4  75.00%   dialogue 1/1", self.hd("progress"))
        self.assertEqual(define.ops(str(self.d / "rec")), {"npc.banker1_west:op3": {"12", "40"}, "loc.door_a:op1": {"12"}})

    def test_a_unit_the_defining_program_measures_true_of_the_code_is_done_with_no_change(self):
        (self.d / "sources").write_text('{"id": "api:Client.getTickCount()", "kind": "api", "source": "RuneLite net.runelite.api.Client", "symbols": [], "measured": true}\n'
                                        '{"id": "api:Scene.getTiles()", "kind": "api", "source": "RuneLite net.runelite.api.Scene", "symbols": [], "measured": false}\n')
        self.hd("define", "server")
        self.assertEqual(self.hd("progress"), "server  1/2  50.00%   api 1/2\n")
        self.assertEqual(self.hd("progress", "server", "--todo"), "api:Scene.getTiles()  RuneLite net.runelite.api.Scene\n")

    def test_the_probe_of_a_landing_keeps_each_methods_last_conclusive_result_and_refuses_one_that_passed_on_live(self):
        import os, subprocess, sys
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        c = self.d / "app"
        (c / "tools").mkdir(parents=True)
        (c / "re/runelite").mkdir(parents=True)   # the store, as ./check leaves it linked
        (c / "tools/api-probe.sh").write_text('#!/bin/sh\nmkdir -p "$1" && cp "$REPORT" "$1/api-probe.tsv"\n')
        (c / "tools/api-probe.sh").chmod(0o755)
        sh(c, "git", "init", "-q", ".", env=self.env)
        sh(c, "git", "add", "-A", env=self.env)
        sh(c, "git", "commit", "-qm", "app", env=self.env)
        tree = sh(c, "git", "rev-parse", "HEAD^{tree}", env=self.env).strip()
        report = lambda *r: (self.d / "report").write_text("# build: b\ninterface\tmethod\tresult\tnative\tevidence\n" + "".join(f"net.runelite.api.Client\t{m}\t{x}\t\te\n" for m, x in r))
        def probe(as_tree):
            env = {**os.environ, **self.env, "HD_STATE": str(self.d / "state"), "CLIENT_BUILD": str(c / "build"), "REPORT": str(self.d / "report"), "HD_TREE": as_tree, "HD_LIVE": "HEAD"}
            code = f"import sys; sys.path[:0] = [{root + '/stack'!r}, {root + '/harness'!r}]; import client_replay; print(chr(10).join(client_replay.probe({str(c)!r}, 'serial', 'x')))"
            return subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True).stdout
        report(("a()", "unreached"), ("b()", "pass"), ("c()", "unreached"))
        (self.d / "seed").write_text("# build: prepared\ninterface\tmethod\tresult\tnative\tevidence\nnet.runelite.api.Client\ta()\tpass\t\tin a fight\n")
        os.environ["API_PROBE"] = str(self.d / "seed")
        self.addCleanup(os.environ.pop, "API_PROBE")
        self.assertIn("ok x api@probe 2 of 3 methods pass (1 shown by this run)", probe(tree))   # no report of live yet: a() is the prepared session's
        report(("a()", "unreached"), ("b()", "mismatch"), ("c()", "pass"))
        self.assertIn("FAIL verify/api@probe x: Client.b() passed on live and is now mismatch", probe("next"))
        kept = (self.d / "state/probe/next.tsv").read_text()
        self.assertEqual([l.split("\t")[2] for l in kept.splitlines()[2:]], ["pass", "mismatch", "pass"])   # a() was not reached: what live showed stands

    def test_every_unit_one_replay_on_live_can_settle_is_filed_at_once_and_measured_by_the_premise(self):
        self.hd("define", "server")
        (self.d / "wiki").write_text("==Standard dialogue==\n* '''Doomsayer:''' Dooooom!\n* {{tact|end}}\n")
        self.assertIn("1 of 1 measurable units filed", self.hd("measure", "server", "--wikitext", self.d / "wiki"))   # live's code names `one`
        self.assertIn("dialogue-doomsayer --premise", self.hd())
        self.assertIn("0 of 0 measurable units filed", self.hd("measure", "server", "--wikitext", self.d / "wiki"))   # a unit a change names is not filed twice
        self.assertIn("1  filed", self.hd("progress", "server", "--gaps"))   # and is no longer a gap to plan: the list has it
        self.assertIn("dialogue-doomsayer: its scenarios are refused", self.land("dialogue-doomsayer", "--premise"))   # the fake server says nothing
        self.assertIn('Agent(dev, "hd show dialogue-doomsayer code")', self.hd())   # a gap, with its criteria frozen and its failing step known

    def test_a_replay_is_compared_with_what_the_official_game_is_recorded_sending_after_the_same_option(self):
        import os, sys
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "stack"))
        import ab
        opened = "    [if_opensub] com=toplevel:mainmodal (164:16), id=shopmain (300), type=modal\n"
        official = ("[1]\n    [opnpc3_v2] npc=(index=4309, id=shop_farming (13339), coord=(1, 2, 0))\n    [varbit] id=clock (12391), old=1, new=2\n[2]\n" + opened +
                    "    [synth_sound] id=2266, loops=1, delay=0\n[3]\n    [if_buttonx] com=shopmain:items (300:16), sub=1\n    [if_opensub] com=toplevel:mainmodal (164:16), id=other (9), type=modal\n")
        again = "    [opnpc3_v1] npc=(index=7, id=shop_farming (13339), coord=(1, 2, 0))\n" + opened   # the sound is not in every recording
        ours = lambda sent: "[9]\n    [opnpc3_v1] npc=(index=1, Agelus (id=13339), coord=(1, 2, 0))\n[10]\n" + sent   # a later decoder, a later revision
        same = "    [if_opensub] com=164:18, id=300, type=modal\n"
        self.assertEqual(ab.compare([ours(same)], [official, again], "npc.shop_farming:op3")[0], [])
        self.assertEqual(ab.compare([ours("    [if_opensub] com=164:16, id=301, type=modal\n")], [official, again], "npc.shop_farming:op3")[0],
                         ["the official game opens interface 300 as modal", "ours alone opens interface 301 as modal"])
        self.assertEqual(ab.compare([ours(same + "    [synth_sound] id=2266, loops=1, delay=0\n")], [official, again], "npc.shop_farming:op3")[0], [])   # seen in one: not required, not refused
        self.assertIn("nothing was compared", ab.compare(["[1]\n"], [official], "npc.shop_farming:op3")[0][0])   # silence is no match
        music = "    [runclientscript] id=music_now_playing_text (3932), types=[], values=[]\n"
        click = "[1]\n    [opnpc3_v2] npc=(index=4309, id=shop_farming (13339), coord=(1, 2, 0))\n"
        cancelled = click + "[2]\n    [move_gameclick] coord=(5, 5, 0)\n" + music   # clicked, then walked elsewhere before arriving
        left = click + opened + "[3]\n    [move_gameclick] coord=(5, 5, 0)\n" + music   # the shop opened, then the player walked off
        self.assertEqual(ab.compare([ours(same)], [cancelled, left], "npc.shop_farming:op3")[0], [])   # what the walk caused is not the option's
        self.assertIsNone(ab.compare([ours(same)], [cancelled], "npc.shop_farming:op3")[0])   # never seen to take place: no sighting

    def test_every_act_after_the_option_that_a_recording_also_shows_is_compared(self):
        import os, sys
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "stack"))
        import ab
        op = "npc.shop_farming:op1"
        def who(index, name):
            return f"local player index: {index}\n[0]\n        [idle] player=(index={index}, name={name}, coord=(1, 2, 0))\n"
        def said(iface, button, *text):
            return (f"    [if_opensub] com=chatbox:chatmodal (162:566), id={iface}, type=modal\n" + "".join(f'    [if_settext] com={iface}:{9 + i}, text="{t}"\n' for i, t in enumerate(text)) +
                    f"    [if_setevents_v2] com={iface}:{button}, start=-1, end=-1, events=[PAUSEBUTTON]\n[7]\n[8]\n")
        menu = ('    [if_opensub] com=162:566, id=chatmenu (219), type=modal\n    [runclientscript] id=chatbox_multi_init (58), types=[string, string], values=["Select an option", "Yes.|No."]\n'
                "    [if_setevents_v2] com=219:1, start=1, end=2, events=[PAUSEBUTTON]\n[7]\n[8]\n")
        shop = "    [if_opensub] com=164:16, id=shopmain (300), type=modal\n[7]\n[8]\n"
        talk = "    [opnpc1_v2] npc=(index=4309, id=shop_farming (13339), coord=(1, 2, 0))\n"
        go = lambda iface, button, sub="": f"    [resume_pausebutton] com={iface}:{button}{sub}\n"
        buy = lambda slot, item="spade (952)", com="300:16": f"    [if_buttonx] com={com}, sub={slot}, obj={item}, op=2\n"
        got = "    [update_inv_partial] com=-1:64209, id=inv (93)\n    [update_inv_partial] com=-1:1, id=farming_shop (31)\n[7]\n[8]\n"
        official = (who(5, "Blurite Rock") + talk + said(229, 2, "Hello, Blurite Rock.<br>Look around.") + go(229, 2) + menu + go(219, 1, ", sub=1") + shop + buy(3) + got + "    [close_modal] \n[9]\n[10]\n")
        def ours(after_page=menu, after_yes=shop, after_buy=got, name="dev one"):   # the button's number, the words' lines and the item's slot are another revision's
            return who(1, name) + talk + said(229, 4, f"Hello, {name}. Look<br>around.") + go(229, 4) + after_page + go(219, 1, ", sub=1") + after_yes + buy(8, com="300:17") + after_buy + "    [client_cheat] cheat=\"tele\"\n"
        self.assertEqual(ab.compare([ours()], [official], op), ([], f"{op} and 3 of the 3 acts that follow it"))
        why = ab.compare([ours(after_page=said(231, 5, "Bye."))], [official], op)[0]   # a later page
        self.assertIn('then button 1 of "Hello, <player>. Look around.": the official game opens interface 219 as modal', why)
        self.assertIn('then button 1 of "Hello, <player>. Look around.": ours alone opens interface 231 as modal', why)
        self.assertEqual(ab.compare([ours(after_yes="[7]\n[8]\n")], [official], op)[0], ['then button 1 (sub=1) of "Select an option / Yes.|No.": the official game opens interface 300 as modal'])
        self.assertEqual(ab.compare([ours(after_buy="[7]\n[8]\n")], [official], op)[0],
                         [f"then if_buttonx com=300, obj=952, op=2: the official game sends inventory {i}" for i in (93, 31)])   # a purchase
        other = who(5, "Blurite Rock") + talk + said(229, 2, "Not today.") + go(229, 2) + said(231, 5, "Bye.")
        self.assertEqual(ab.compare([ours()], [other], op), ([], f"{op} and 0 of the 3 acts that follow it"))   # another page is another act, and the count says so
        trade = who(5, "x") + talk.replace("opnpc1", "opnpc3").replace("id=shop_farming (13339)", "Farmer (id=13339)") + shop + buy(3) + "[7]\n[8]\n"
        self.assertEqual(ab.compare([ours()], [talk + said(229, 2, "Not today."), trade], op)[0],
                         [f"then if_buttonx com=300, obj=952, op=2: ours alone sends inventory {i}" for i in (93, 31)])   # the same purchase, reached by Trade
        clicked = who(5, "x") + talk + said(229, 2, "Not today.") + buy(3) + buy(3) + got   # twice before the server answered: neither answer is known
        self.assertEqual(ab.compare([ours()], [clicked], op), ([], f"{op} and 0 of the 3 acts that follow it"))
        timer = "    [runclientscript] id=health_regen_timer (4716), types=[int], values=[100]\n"
        walked = official.replace(got, timer + got) + "    [move_gameclick] coord=(5, 5, 0)\n[11]\n" + timer
        self.assertEqual(ab.compare([ours()], [walked], op)[0], [])   # what comes after a mere walk comes on its own
        folder = self.d / "recordings"
        folder.mkdir()
        for name, text in (("7", official), ("12", trade), ("9", talk.replace("13339", "4").replace("shop_farming", "other")), ("12.again", trade)):
            (folder / f"{name}.txt").write_text(text)
        self.assertEqual([os.path.basename(p) for p in ab.recordings(str(folder), ["7"], op)], ["7.txt", "12.txt"])   # by number, whatever a decoder names it

    def test_unbuilt_changes_are_played_on_live_together_and_a_generated_one_that_passes_is_closed(self):
        said = TALK[0]["steps"][-1]["expect"]["text"]
        self.hd("define", "server")
        self.change("gen", criteria=[{**TALK[0], "generated": True}], unit="talk:one")
        self.change("own", criteria=TALK[:1], unit="talk:one")
        self.change("new", criteria=[{**TALK[0], "steps": [{"tool": "get_dialogue", "arguments": {}, "expect": {"text": "Something else"}}]}], unit="talk:one")
        self.assertIn("land.py gen new own --premise", self.hd())
        self.assertEqual(sum(l.startswith("premise ") for l in self.hd().splitlines()), 1)
        (self.d / "dialogue").write_text(said)   # live says it already
        out = self.land("gen", "new", "own", "--premise")
        self.assertIn("gen: its scenarios pass on live", out)
        self.assertIn("new: its scenarios are refused", out)
        self.assertEqual(self.next("gen"), "")   # closed: a program wrote what it expects, and live does it
        self.assertIn("already does it", (self.d / "changes/gen/change.md").read_text())
        self.assertIn("pass on live", self.next("own"))   # its dev wrote it: the user's close
        self.assertIn("Agent(dev", self.next("new"))
        self.change("other", criteria=[{"id": "scope", "text": "t", "source": "s", "paths": ["a.txt"]}])
        self.commit("other", a_txt="1\n")
        self.hd("ready", "other")
        self.land("other")   # live moves: nothing is played again
        self.assertNotIn("premise", self.hd())

    def test_a_blocker_filed_on_another_track_is_waited_for(self):
        self.change("app", track="client")
        self.hd("new", "srv", "--track", "server", "--title", "fix: what app needs", "--blocks", "app")
        self.assertIn("dep srv has not landed", self.next("app"))
        self.hd("new", "y", "--track", "server", "--title", "t", "--blocks", "nothing", ok=1)

    def test_holds_tiers_and_the_agent_count(self):
        for n in range(5):
            self.change(f"c{n}")
        self.change("later", priority="P3")
        self.assertEqual(self.hd().count("Agent("), 3)
        self.assertEqual(self.next("later"), "")
        self.change("needs", priority="P0", deps=["later"])
        self.assertIn(" P0 ", self.next("later"))   # it takes the tier of what waits on it
        self.hd("hold", "c0", "not now")
        self.assertIn("held: not now", self.next("c0"))
        self.hd("hold", "c0", "--lift")
        self.hd("close", "c0", "no")
        self.assertEqual(self.next("c0"), "")

    def test_a_repo_it_does_not_drive_is_neither_listed_nor_moved(self):
        self.passed("x", a_txt="1\n")
        self.cfg["drives"] = ["client"]
        (self.d / "hd.yaml").write_text(json.dumps(self.cfg))
        before = self.live()
        self.assertEqual(self.next("x"), "")
        self.assertIn("another one does", self.land("x", ok=75))
        self.land("--deploy", "server", ok=75)
        self.assertEqual(self.live(), before)
        self.land("x", "--check")   # reading is allowed

    def test_the_list_changes_nothing(self):
        self.passed("x", a_txt="1\n")
        refs = lambda: self.git("server", "for-each-ref")
        files = lambda: sorted((str(p), p.stat().st_mtime_ns) for p in (self.d / "changes").rglob("*"))
        before = refs(), files()
        self.assertEqual(self.hd(), self.hd())
        self.assertEqual((refs(), files()), before)


if __name__ == "__main__":
    unittest.main()
