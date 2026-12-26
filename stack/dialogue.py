#!/usr/bin/env python3
"""A dialogue's criteria from its wiki transcript (docs/ARCHITECTURE.md "Stack"): one scenario for each way through each
section, every line, speaker and option an `expect`, so what is said is replayed and never judged.

  stack/dialogue.py <npc> [--option Talk-to] [--section <heading>]... [--file <wikitext>]   prints criteria as JSON
A section is named by its heading, or parent/heading; none means every section that is a dialogue. The steps start at the
click on the npc: how the player gets there and the state a section needs (a quest's stage) go before them, and are the
author's. A scenario ends where the transcript does: at its end, or at the first thing it does that is not a line (a shop
opens, an item is given), which the row carries as `then`: hd reads a shop of the definition with that shop's own steps;
any other is named in the criterion's text for a reading step to check.
"""
import json
import re
import subprocess
import sys

API = "https://oldschool.runescape.wiki/api.php?action=query&prop=revisions&rvprop=content|timestamp&rvslots=main&format=json&titles="


def fetch(npc: str) -> tuple:
    """The transcript's wikitext and the day of its revision."""
    out = subprocess.run(["curl", "-s", "-A", "openrune-research", API + "Transcript:" + npc.replace(" ", "_")], capture_output=True, text=True).stdout
    page = next(iter(json.loads(out)["query"]["pages"].values()))
    if "revisions" not in page:
        raise SystemExit(f"dialogue: the wiki has no Transcript:{npc}")
    r = page["revisions"][0]
    return r["slots"]["main"]["*"], r["timestamp"][:10]


def plain(s: str) -> str:
    s = re.sub(r"\{\{sic\}\}", "", s)
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"\{\{(?:colou?r)\|[^|}]*\|([^}]*)\}\}", r"\1", s)
    return re.sub(r"'{2,}", "", s).strip()


def sections(text: str) -> dict:
    """heading path -> its lines as (depth, kind, speaker, text): kind line | option | box | act | end."""
    out, path = {}, []
    for raw in text.splitlines():
        if m := re.match(r"(={2,})\s*(.*?)\s*=+\s*$", raw):
            path = path[:len(m[1]) - 2] + [plain(m[2])]
        elif m := re.match(r"(\*+)\s*(.*)$", raw):
            depth, body = len(m[1]), m[2].strip()
            if o := re.match(r"\{\{topt\|(.*)\}\}$", body):
                row = (depth, "option", "", plain(o[1]))
            elif o := re.match(r"\{\{tact\|(.*)\}\}$", body):
                row = (depth, "end" if o[1].strip() == "end" else "act", "", plain(o[1]))
            elif o := re.match(r"\{\{tbox\|(.*)\}\}$", body):
                row = (depth, "box", "", plain(o[1]))
            elif o := re.match(r"'''(.*?):'''\s*(.*)$", body):
                if "{{overhead" in o[2]:
                    continue
                row = (depth, "line", plain(o[1]), plain(o[2]))
            else:
                continue   # a select title, a note: nothing the client shows as a line
            out.setdefault("/".join(path), []).append(row)
    return out


def ways(rows: list, i: int = 0, depth: int = 1) -> list:
    """Every way through rows from i at this depth: a list of ways, each a list of (kind, speaker, text | [options], pick)."""
    way = []
    while i < len(rows) and rows[i][0] >= depth:
        d, kind, who, text = rows[i]
        if kind != "option":
            way.append((kind, who, text, 0))
            i += 1
            if kind in ("end", "act"):
                return [way]
            continue
        menu, j = [], i   # the options of one menu: the option rows at this depth up to the next row that is not below one
        while j < len(rows) and rows[j][0] >= depth and (rows[j][0] > depth or rows[j][1] == "option"):
            if rows[j][0] == depth:
                menu.append((rows[j][3], j))
            j += 1
        names, out = [t for t, _ in menu], []
        for n, (t, at) in enumerate(menu, 1):
            below = ways(rows, at + 1, depth + 1) or [[]]
            for b in below:
                rest = [] if b and b[-1][0] in ("end", "act") else (ways(rows, j, depth) or [[]])[0]
                out.append(way + [("options", "", names, n)] + b + rest)
        return out
    return [way] if way else []


def expect(kind: str, who: str, text) -> dict:
    if kind == "line":
        return {"type": "player", "text": text} if who == "Player" else {"type": "npc", "speaker": who, "text": text}
    if kind == "options":
        return {"type": "options", "options": [{"option": n, "text": t} for n, t in enumerate(text, 1)]}
    if kind == "end":
        return {"type": "none"}
    return {"text": text}


def steps(npc: str, option: str, way: list) -> tuple:
    """The steps of one way, and what it does at its end that is not a line ('' when it just ends)."""
    out = [{"tool": "interact_npc", "arguments": {"npcName": npc, "option": option}},
           {"tool": "wait_for", "arguments": {"condition": "dialogue", "timeoutMs": 60000}}]
    read, then = "get_dialogue", ""
    for kind, who, text, pick in way:
        if kind == "act":
            then = text
            break
        out.append({"tool": read, "expect": expect(kind, who, text)})
        read = "continue_dialogue"
        if kind == "options":   # the answer of a pick still shows the options: what follows is read two ticks later
            out += [{"tool": "select_option", "arguments": {"option": pick}}, {"tool": "wait_for", "arguments": {"condition": "ticks", "value": 2}}]
            read = "get_dialogue"
    return out, then


def criteria(npc: str, text: str, day: str, option: str = "Talk-to", only=()) -> list:
    found, out = sections(text), []
    if missing := [s for s in only if not any(k == s or k.endswith("/" + s) for k in found)]:
        raise SystemExit(f"dialogue: Transcript:{npc} has no section {', '.join(missing)}; it has: {', '.join(found)}")
    for name, rows in found.items():
        if only and not any(name == s or name.endswith("/" + s) for s in only):
            continue
        for way in ways(rows):
            picks = [t[pick - 1] for kind, _, t, pick in way if kind == "options"]
            s, then = steps(npc, option, way)
            slug = re.sub(r"[^a-z0-9]+", "-", " ".join([name.split("/")[-1], *picks]).lower()).strip("-")[:60]
            out.append({"id": slug, "on": ["admin"],
                        "text": f"{option} on {npc}, {name}" + (f", picking {' then '.join(repr(p) for p in picks)}" if picks else "")
                                + ": every line, its speaker and its options as the transcript has them"
                                + (f"; then: {then} (add the step that reads it)" if then else ", to its end"),
                        "source": f"https://oldschool.runescape.wiki/w/Transcript:{npc.replace(' ', '_')} (revision {day}), section {name}",
                        "steps": s, **({"then": then} if then else {})})
    return out


def main(a: list) -> int:
    opt = {"--option": ["Talk-to"], "--section": [], "--file": []}
    rest, i = [], 0
    while i < len(a):
        if a[i] in opt:
            opt[a[i]].append(a[i + 1]); i += 2
        else:
            rest.append(a[i]); i += 1
    if len(rest) != 1:
        print(__doc__)
        return 2
    text, day = (open(opt["--file"][-1]).read(), "file") if opt["--file"] else fetch(rest[0])
    print(json.dumps(criteria(rest[0], text, day, opt["--option"][-1], opt["--section"]), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
