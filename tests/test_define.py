"""stack/define.py, the whole program: a wiki, lookups and a server's clone stand in, no committed list of units."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

DEFINE = Path(__file__).resolve().parents[1] / "stack/define.py"
CURL = """#!/usr/bin/env python3
import json, sys
a = " ".join(sys.argv)
if "categorymembers" in a:
    print(json.dumps({"query": {"categorymembers": [{"ns": 0, "title": "Hans's Shop"} if a.endswith(":Shops") else {"ns": 120, "title": "Transcript:Hans"}]}}))
else:
    text = "{{Infobox Shop\\n|owner = [[Hans]]\\n}}" if "titles=Hans's" in a else "==Standard dialogue==\\n* '''Hans:''' Hello.\\n* {{tact|opens=Hans's Shop}}\\n"
    print(json.dumps({"query": {"pages": {"1": {"title": a.split("titles=")[1], "revisions": [{"slots": {"main": {"*": text}}}]}}}}))
"""
# osrs-mcp's answers: a query's matches listed to 25 at most, its log on stdout and stderr both; with `older`, in the words
# it had before upstream's #788, and to 7 at most
LOOKUPS = """#!/usr/bin/env python3
import json, os, sys
D = os.path.dirname(os.path.abspath(__file__))
if os.path.exists(D + "/none"): sys.exit('osrs-mcp: no server "live"')
OLDER = os.path.exists(D + "/older")
TABLES = {"quest": 0, "hiscores_skill_info": 79, "hiscores_bosses_info": 81, "minigame_teleport": 214}
ROWS = {i: ("quest_q%d" % i, 0) for i in range(150)} | {200: ("miniquest_m", 0), 300: ("hiscores_skill_attack", 79), 301: ("hiscores_bosses_zulrah", 81), 302: ("minigame_soul_wars", 214), 303: ("other", 5)}
for line in sys.stdin:
    m = json.loads(line)
    if "id" not in m: continue
    print("07:42:48 INFO a line of the log"); print("07:42:48 INFO another", file=sys.stderr)
    a, text = m["params"].get("arguments", {}), ""
    if m["params"].get("name") == "cache_search":
        assert a["cache"] == "LIVE" and a["type"] == "dbrow", a
        hits = [x for x in ("DBRowType(id=%d, tableId=%d, rscmName=null)" % (i, t) for i, (_, t) in ROWS.items()) if a["query"] in x]
        shown = hits[:min(a["limit"], 7 if OLDER else 25)]
        text = "Cache: LIVE\\nFound %d cache matches; showing %d.\\n" % (len(hits), len(shown)) if OLDER else "LIVE %d/%d\\n" % (len(shown), len(hits))
        text = text + "\\n".join(shown) if hits and not os.path.exists(D + "/rowless") else "No cache entries matched cache='LIVE' type='dbrow' query='%s'." % a["query"]
    elif a:
        key, n = ("dbrow." + ROWS[a["id"]][0], a["id"]) if a["table"] == "dbrow" else (a["query"], TABLES.get(a["query"].split(".")[1]))
        text = "No gameval entries matched query='%s' table='dbtable'." % key if n is None or os.path.exists(D + "/unnamed") else "Found 1 gameval entry:\\nKey: %s\\nID: %d\\nSource: merged" % (key, n) if OLDER else "%s=%d" % (key, n)
    print(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": {"content": [{"type": "text", "text": text}]}}), flush=True)
"""


class Define(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        d = self.d = Path(t.name)
        for path, text in (("bin/curl", CURL), ("root/mcp/osrs-mcp.sh", LOOKUPS), ("server/osrs-dumps/dump.npc", "[hans]\nname=Hans\nop1=Talk-to\nop3=Trade\n"),
                           ("rec/12.txt", "    [opnpc1_v1] npc=(index=1, id=hans (0), coord=(3221, 3219, 0))\n    [oploc1_v2] id=door_a (27), coord=(1, 2, 0)\n")):
            (d / path).parent.mkdir(parents=True, exist_ok=True)
            (d / path).write_text(text)
            (d / path).chmod(0o755)
        for c in (["init", "-q", "."], ["add", "-A"], ["-c", "user.name=dev", "-c", "user.email=dev@example.invalid", "commit", "-qm", "server"]):
            subprocess.run(["git", *c], cwd=d / "server", check=True)

    def define(self):
        env = {**os.environ, "PATH": f"{self.d / 'bin'}:{os.environ['PATH']}", "HD_ROOT": str(self.d / "root"), "HD_LIVE": "HEAD", "HD_RECORDINGS": str(self.d / "rec")}
        return subprocess.run([sys.executable, str(DEFINE)], cwd=self.d / "server", env=env, capture_output=True, text=True, timeout=60)

    def test_the_units_are_what_the_wiki_the_recordings_and_the_caches_tables_show_when_it_runs(self):
        r = self.define()
        self.assertEqual((r.returncode, r.stderr), (0, ""))
        units = {u["id"]: u for u in map(json.loads, r.stdout.splitlines())}
        self.assertEqual({k for k in units if not k.startswith("quest:q")},
                         {"dialogue:Hans", "shop:Hans's Shop", "loc.door_a:op1", "quest:miniquest_m", "skill:attack", "boss:zulrah", "minigame:soul_wars"})
        self.assertEqual((units["shop:Hans's Shop"]["npc"], units["dialogue:Hans"]["ways"], units["dialogue:Hans"].get("open")), ("Hans", 1, None))   # his own shop: the way is whole
        self.assertEqual(sum(k.startswith("quest:q") for k in units), 150)   # more rows than one answer of the lookups holds
        self.assertEqual(units["boss:zulrah"], {"id": "boss:zulrah", "kind": "boss", "source": "cache dbrow.hiscores_bosses_zulrah=301 dbtable.hiscores_bosses_info=81", "symbols": []})

    def test_the_units_are_the_same_whatever_the_words_and_the_limit_of_the_lookups_answers(self):
        now = self.define()
        (self.d / "root/mcp/older").touch()
        self.assertEqual((now.returncode, now.stdout), (0, self.define().stdout))

    def test_an_answer_that_shows_no_table_or_no_row_fails_it_and_is_said(self):
        for lacks, what in (("rowless", "show no row of any table"), ("unnamed", "name no table quest")):
            with self.subTest(lacks):
                (self.d / "root/mcp" / lacks).touch()
                r = self.define()
                self.assertEqual((r.returncode, r.stdout, r.stderr), (1, "", f"define: the lookups {what}\n"))
                (self.d / "root/mcp" / lacks).unlink()

    def test_with_no_lookups_it_fails_and_says_why(self):
        (self.d / "root/mcp/none").touch()
        r = self.define()
        self.assertEqual((r.returncode, r.stdout), (1, ""))
        self.assertIn('define: the lookups ended: osrs-mcp: no server "live"', r.stderr)
