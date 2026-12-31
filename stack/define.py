#!/usr/bin/env python3
"""The units of the server's definition of done that its sources show today (docs/ARCHITECTURE.md "The definition"), a
JSON object a line: {id, kind, source, symbols[, of]}. Run by `hd define fork` in the server's clone, HD_LIVE its live commit.

HD_RECORDINGS is hd.yaml's `recordings`: the folder of RSProx recordings of the official game, decoded to text.

  dialogue:<npc>   every NPC transcript of the wiki (Category:NPC dialogue); stack/dialogue.py writes its scenarios
  shop:<page>      every shop page of the wiki (Category:Shops), `npc` its owner; stack/shop.py writes its scenarios
  quest: boss: skill: minigame:   the rows of the official cache's own tables of them (TABLES), asked of the lookups
                   (HD_ROOT's mcp/osrs-mcp.sh): coarse, until an analysis defines their parts
  npc.<symbol>:op<n>  loc.<symbol>:op<n>   every option a player of the official game is recorded using on an NPC or a
                   scenery object (RSProx): a recording added to the folder adds its units at the next `hd define`.
                   Talk-to on a dialogue's NPC and Trade on a shop's owner are no units of their own: they are that unit's
                   `recorded`, {option: recordings}
A unit's symbols are the cache's NPCs of its name (osrs-dumps/dump.npc at HD_LIVE): what the code names it by.
"""
import json
import os
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dialogue  # noqa: E402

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


def texts(titles: list) -> dict:
    """Each page's wikitext, fifty pages a request."""
    out = {}
    for i in range(0, len(titles), 50):
        r = subprocess.run(["curl", "-sfG", "-A", "openrune-research", "https://oldschool.runescape.wiki/api.php", "-d", "action=query", "-d", "prop=revisions", "-d", "rvprop=content",
                            "-d", "rvslots=main", "-d", "format=json", "--data-urlencode", "titles=" + "|".join(titles[i:i + 50])], capture_output=True, text=True)
        if r.returncode:
            raise SystemExit("define: the wiki did not answer for the shops' pages")
        for p in json.loads(r.stdout)["query"]["pages"].values():
            if "revisions" in p:
                out[p["title"]] = p["revisions"][0]["slots"]["main"]["*"]
    return out


def npcs() -> tuple:
    """An NPC's name in the game -> the symbols the cache gives it; and each symbol's options, {name: n}."""
    dump = subprocess.run(["git", "show", os.environ["HD_LIVE"] + ":osrs-dumps/dump.npc"], capture_output=True, text=True).stdout
    named, options, symbol = {}, {}, ""
    for line in dump.splitlines():
        if m := re.fullmatch(r"\[([a-z0-9_]+)\]", line):
            symbol = "npc." + m[1]
        elif symbol and line.startswith("name="):
            named.setdefault(line[5:].strip().lower(), []).append(symbol)
        elif symbol and (m := re.fullmatch(r"op(\d)=(.+)", line)):
            options.setdefault(symbol, {})[m[2].strip()] = m[1]
    return named, options


def unit(id: str, kind: str, source: str, symbols: list, option: str, options: dict, seen: dict, claimed: set, **more) -> dict:
    """A unit, with the recordings of the option that opens it: what the official game is seen to do when it is used."""
    recorded = {}
    for s in symbols:
        op = f"{s}:op{options.get(s, {}).get(option, '')}"
        if op in seen:
            recorded[op] = sorted(seen[op], key=lambda x: (len(x), x))
            claimed.add(op)
    if recorded:
        source += "; rsprox " + ", ".join(sorted({i for ids in recorded.values() for i in ids}, key=lambda x: (len(x), x))[:5])
    at = next((AT[op] for op in recorded if op in AT), None)
    return {"id": id, "kind": kind, "source": source, "symbols": symbols, **({"recorded": recorded} if recorded else {}), **({"at": at} if at else {}), **more}


def ops(folder: str) -> dict:
    """What the recordings show a player do: unit id -> the recordings it is in."""
    r = subprocess.run("grep -oHE '\\[op(npc|loc)[0-9]_v[0-9]+\\] [^)]*id=[a-z0-9_]+( \\([0-9]+\\), coord=\\([0-9]+, [0-9]+, [0-9]+\\))?' -- *.txt", shell=True, cwd=folder, capture_output=True, text=True)
    out = {}
    for line in r.stdout.splitlines():
        m = re.fullmatch(r"(\d+)\.txt:\[op(npc|loc)(\d)_v\d+\] .*id=([a-z0-9_]+)(?: \(\d+\), coord=\((\d+), (\d+), (\d+)\))?", line)   # <id>.txt: another decoding of one (1098.fc-filters) is not a second recording
        if not m:
            continue
        op = f"{m[2]}.{m[4]}:op{m[3]}"
        out.setdefault(op, set()).add(m[1])
        if m[5]:
            AT.setdefault(op, [int(m[5]), int(m[6]), int(m[7])])   # where it stood when the option was used
    return out


TABLES = {"quest": ("quest", "quest_"), "skill": ("hiscores_skill_info", "hiscores_skill_"),   # kind -> the cache's table, what its rows' names start with
          "boss": ("hiscores_bosses_info", "hiscores_bosses_"), "minigame": ("minigame_teleport", "minigame_")}


def tables() -> list:
    """A unit for each row of the official cache's TABLES, as osrs-mcp answers now. Its answers are text upstream words as it
    likes: only the gamevals, their numbers and the rows are read of them, never a header, a count or a limit."""
    log = tempfile.TemporaryFile("w+")   # the server's own log: a line for each request, wanted only when it ends
    p = subprocess.Popen([os.path.join(os.environ["HD_ROOT"], "mcp/osrs-mcp.sh")], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log, text=True)

    def ended() -> SystemExit:
        p.wait()
        log.seek(0)
        return SystemExit("define: the lookups ended: " + "".join(log.readlines()[-5:]).strip())

    def send(**msg) -> None:
        p.stdin.write(json.dumps({"jsonrpc": "2.0", **msg}) + "\n")
        p.stdin.flush()

    def ask(method: str, params: dict) -> dict:
        try:
            send(id=1, method=method, params=params)   # one request at a time: one id
        except OSError:
            raise ended()
        for line in p.stdout:
            if line.startswith("{") and (msg := json.loads(line)).get("id") == 1:   # the server logs on its stdout too
                if "result" not in msg or msg["result"].get("isError"):
                    raise SystemExit(f"define: the lookups refused {params}: {line.strip()[:300]}")
                return msg["result"]
        raise ended()

    def look(tool: str, **arguments) -> str:
        return ask("tools/call", {"name": tool, "arguments": arguments})["content"][0]["text"]

    def found(pattern: str, text: str, what: str) -> str:
        if not (m := re.search(pattern, text)):
            raise SystemExit(f"define: the lookups name no {what}")
        return m[1]

    def listed(query: str) -> set:
        """The rows an answer lists, (id, table): not all that match, where it is as long as an answer gets."""
        return set(re.findall(r"DBRowType\(id=(\d+), tableId=(\d+),", look("cache_search", cache="LIVE", type="dbrow", query=query, limit=100)))

    def rows(end: str, table: str) -> set:
        """Every row of a table whose `id=<n>` ends so: a full answer is asked for again by the character before."""
        some = listed(f"{end}, tableId={table},")
        return some if len(some) < full else some.union(*(rows(c + end, table) for c in "=0123456789"))

    out = []
    try:
        ask("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "define", "version": "1"}})
        send(method="notifications/initialized")
        if not (full := len(listed(", tableId="))):   # every row of the cache matches: what is listed is the most an answer holds
            raise SystemExit("define: the lookups show no row of any table")
        for kind, (table, prefix) in TABLES.items():
            t = found(rf"dbtable\.{table}\b\D*(\d+)", look("gameval_search", table="dbtable", query="dbtable." + table), "table " + table)
            if not (ids := {int(row) for row, of in rows("", t) if of == t}):
                raise SystemExit(f"define: the lookups show no row of {table}")
            for row in sorted(ids):
                name = found(r"dbrow\.(\w+)", look("gameval_search", table="dbrow", id=row), f"row {row} of {table}")
                out.append({"id": f"{kind}:{name.removeprefix(prefix)}", "kind": kind, "source": f"cache dbrow.{name}={row} dbtable.{table}={t}", "symbols": []})
    finally:
        try:
            p.communicate()   # its stdin closed, the launcher removes the server
        except OSError:   # it had ended, a request unread
            pass
        log.close()
    return out


AT = {}   # option -> the tile its target stood on in a recording


def main() -> int:
    (named, options), claimed = npcs(), set()
    seen = ops(os.environ["HD_RECORDINGS"]) if os.environ.get("HD_RECORDINGS") else {}
    out = []
    shops = members("Shops")
    pages = texts(shops)
    owners = {p: [o.strip() for o in re.findall(r"\[\[([^\]|#]+)", (re.search(r"\|\s*owner\s*=\s*(.*)", pages.get(p, "")) or ["", ""])[1])] for p in shops}
    keeper = {p: next(iter(o), "") for p, o in owners.items()}
    talks = members("NPC_dialogue")
    said = texts(talks)
    for title in talks:   # with what its generated scenarios leave for a run to complete
        npc = title.removeprefix("Transcript:")
        all_named = named.get(npc.lower(), [])
        able = [s for s in all_named if "Talk-to" in options.get(s, {})]   # of the cache's NPCs of this name, those one can talk to
        starts = {o.lower(): o for s in able for o in options.get(s, {}) if o != "Talk-to"}   # a heading that is another of their options
        starts = {h: o for h, o in starts.items() if re.search(r"^=+\s*" + re.escape(h) + r"\s*=+\s*$", said.get(title, ""), re.I | re.M)}
        try:
            ways, left = dialogue.stops(said.get(title, ""), npc, keeper, starts)
        except Exception:
            ways, left = 0, {"unread": 1}
        if all_named and not able:
            left = {"untalked": ways}   # no NPC of the name has Talk-to: its lines are said some other way
        out.append(unit("dialogue:" + npc, "dialogue", "wiki " + title, able or all_named, "Talk-to", options, seen, claimed, ways=ways,
                        **({"open": left} if left else {}), **({"starts": starts} if starts else {})))
    for page in shops:
        symbols = [s for o in owners[page] for s in named.get(o.lower(), [])]
        out.append(unit("shop:" + page, "shop", "wiki " + page, symbols, "Trade", options, seen, claimed, **({"npc": keeper[page]} if keeper[page] else {})))
    for op, ids in sorted(seen.items()):   # an option no dialogue or shop accounts for: a unit of its own
        if op not in claimed:
            ids = sorted(ids, key=lambda s: (len(s), s))
            out.append({"id": op, "kind": "op", "source": "rsprox " + ", ".join(ids[:5]) + (f" and {len(ids) - 5} more" if len(ids) > 5 else ""), "symbols": [op.split(":")[0]]})
    out += tables()
    print("\n".join(json.dumps(u, ensure_ascii=False) for u in out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
