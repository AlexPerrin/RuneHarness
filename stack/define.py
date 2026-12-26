#!/usr/bin/env python3
"""The units of the server's definition of done that its sources show today (docs/ARCHITECTURE.md "The definition"), a
JSON object a line: {id, kind, source, symbols[, of]}. Run by `hd define fork` in the server's clone, HD_LIVE its live commit.

  stack/define.py [<folder of RSProx recordings decoded to text>]

  dialogue:<npc>   every NPC transcript of the wiki (Category:NPC dialogue); stack/dialogue.py writes its scenarios
  shop:<page>      every shop page of the wiki (Category:Shops); stack/shop.py writes its scenarios
  quest: boss: skill: minigame:   the cache's own tables of them: coarse, until an analysis defines their parts
  npc.<symbol>:op<n>  loc.<symbol>:op<n>   every option a player of the official game is recorded using on an NPC or a
                   scenery object (RSProx): a recording added to the folder adds its units at the next `hd define`
A unit's symbols are the cache's NPCs of its name (osrs-dumps/dump.npc at HD_LIVE): what the code names it by.
"""
import json
import os
import re
import subprocess
import sys

API = "https://oldschool.runescape.wiki/api.php?action=query&list=categorymembers&cmlimit=500&format=json&cmtitle=Category:"


def members(category: str) -> list:
    out, more = [], ""
    while True:
        r = subprocess.run(["curl", "-sf", "-A", "openrune-research", API + category + more], capture_output=True, text=True)
        if r.returncode:
            raise SystemExit(f"define: the wiki did not answer for {category}")
        page = json.loads(r.stdout)
        out += [m["title"] for m in page["query"]["categorymembers"] if m["ns"] in (0, 120)]
        if "continue" not in page:
            return out
        more = "&cmcontinue=" + page["continue"]["cmcontinue"]


def npcs() -> dict:
    """An NPC's name in the game -> the symbols the cache gives it."""
    dump = subprocess.run(["git", "show", os.environ["HD_LIVE"] + ":osrs-dumps/dump.npc"], capture_output=True, text=True).stdout
    out, symbol = {}, ""
    for line in dump.splitlines():
        if m := re.fullmatch(r"\[([a-z0-9_]+)\]", line):
            symbol = m[1]
        elif symbol and line.startswith("name="):
            out.setdefault(line[5:].strip().lower(), []).append("npc." + symbol)
            symbol = ""
    return out


def ops(folder: str) -> dict:
    """What the recordings show a player do: unit id -> the recordings it is in."""
    r = subprocess.run("grep -oHE '\\[op(npc|loc)[0-9]_v[0-9]+\\] [^)]*id=[a-z0-9_]+' -- *.txt", shell=True, cwd=folder, capture_output=True, text=True)
    out = {}
    for line in r.stdout.splitlines():
        m = re.fullmatch(r"(.+)\.txt:\[op(npc|loc)(\d)_v\d+\] .*id=([a-z0-9_]+)", line)
        out.setdefault(f"{m[2]}.{m[4]}:op{m[3]}", set()).add(m[1])
    return out


def main() -> int:
    named = npcs()
    for unit, seen in sorted(ops(sys.argv[1]).items()) if len(sys.argv) > 1 else ():
        ids = sorted(seen, key=lambda s: (len(s), s))
        print(json.dumps({"id": unit, "kind": "op", "source": "rsprox " + ", ".join(ids[:5]) + (f" and {len(ids) - 5} more" if len(ids) > 5 else ""), "symbols": [unit.split(":")[0]]}))
    for title in members("NPC_dialogue"):
        npc = title.removeprefix("Transcript:")
        print(json.dumps({"id": "dialogue:" + npc, "kind": "dialogue", "source": "wiki " + title, "symbols": named.get(npc.lower(), [])}, ensure_ascii=False))
    for page in members("Shops"):
        print(json.dumps({"id": "shop:" + page, "kind": "shop", "source": "wiki " + page, "symbols": []}, ensure_ascii=False))
    with open(os.path.join(os.environ["HD_ROOT"], "harness/goals/server-content.json")) as f:   # the cache's tables, as osrs-mcp listed them
        for u in json.load(f):
            print(json.dumps({"id": u["unit"], "kind": u["unit"].split(":")[0], "source": "cache " + u["source"], "symbols": []}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
