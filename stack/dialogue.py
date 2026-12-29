#!/usr/bin/env python3
"""A dialogue's criteria from its wiki transcript (docs/ARCHITECTURE.md "Stack"): one scenario for each way through each
section, every line, speaker and option an `expect`, so what is said is replayed and never judged.

  stack/dialogue.py <npc> [--option Talk-to] [--section <heading>]... [--file <wikitext>]   prints criteria as JSON
A section is named by its heading, or parent/heading; none means every section that is a dialogue. The steps start at the
click on the npc: how the player gets there and the state a section needs (a quest's stage) go before them, and are the
author's. A way that returns is followed: to options the transcript has shown (previous, initial, other: they are read, not
picked; previous straight under an option is the menu before the one it is on; previous2 and previous3 there are a run's to read
where the menu picked on may be counted or not), on below (continues), or through the branch of the same option above or below. A scenario ends where the
transcript does: at its end, or at the first thing it does that is not a line (a shop opens, an item is given). One item named by its own wiki page is read in the inventory. Any other the
row carries as `then`: hd reads a shop of the definition that the npc runs with that shop's own steps;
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


NOTES = re.compile(r"<!--.*?-->|</?nowiki>|\{\{(?:sic|fact|\^|efn|anchor)(?:\|[^{}]*)?\}\}", re.I | re.S)   # what the wiki's editors say to its readers


def plain(s: str) -> str:
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"\{\{(?:colou?r)\|[^|}]*\|([^}]*)\}\}", r"\1", s, flags=re.I)
    return re.sub(r"'{2,}", "", s).strip()


def template(name: str, body: str) -> tuple:
    """A line that is one of the wiki's templates: (its parameters without a name, those with one, what follows it), () for another line."""
    m = re.match(r"\{\{" + name + r"\|((?:[^{}]|\{\{[^{}]*\}\})*)\}\}(.*)$", body, re.I)
    if not m:
        return ()
    said, named = [], {}
    for p in re.split(r"\|(?![^\[\]]*\]\])(?![^{}]*\}\})", m[1]):   # not the bar of a link or of a template inside
        if n := re.match(r"\s*([a-z]\w*)\s*=(.*)$", p, re.I):
            named[n[1].lower()] = plain(n[2])
        else:
            said.append(plain(p))
    return said or [""], named, plain(m[2])


def option(body: str) -> tuple:
    """An option's (text, the condition it is shown under), () for another line: the condition is a parameter before or after
    the text (cond, or the wiki's own slip cont), or a note after the template."""
    if not (t := template("topt", body)):
        return ()
    said, named, after = t
    return said[-1], " ".join(c for c in (named.get("cond"), named.get("cont"), *(p for p in said[:-1] if p != "cond"), after) if c)


def shown(menu: list, pick: int = 0) -> tuple:
    """The step of a menu of (text, condition), its option `pick` taken: ("options", what a run sets, [(number, text)], the
    number to pick). An option under a condition is there for certain only when it is picked; after one that is not, a
    number depends on the account and is None."""
    out, state, sure, at = [], [], True, 0
    for n, (text, cond) in enumerate(menu, 1):
        if cond and pick:   # a menu returned to is only read
            state.append(f"{text!r} is {'' if n == pick else 'not '}shown ({cond.rstrip(':.')})")
        if cond and n != pick:
            sure = False
            continue
        out.append((len(out) + 1 if sure else None, text))
        at = len(out) if n == pick else at
    return "options", state, out, at


SHOWN = {"previous": 1, "previous2": 2, "previous3": 3, "initial": 0}   # the menu a way returns to: how many back, 0 the first; straight under an option `previous` is one more, a number is a run's where one more is a menu too
SAME = {"above": -1, "above2": -1, "seeabove": -1, "below": 1, "below2": 1, "seebelow": 1}
RETURNS = {*SHOWN, *SAME, "other", "continue", "continues"}


def there(rows: list, i: int) -> int:
    """The row whose branch the 'same as above' (or below) at row i names, -1 for none: under an option, the nearest option of
    the same text that way in the page; after a line, the one other place that way that says the line. Neither is a place
    that itself says only 'same as' next, nor one row i is under."""
    key, d, _, _, text = rows[i]
    at = i - 1
    if at < 0 or rows[at][2] not in ("option", "line"):
        return -1
    under = rows[at][2] == "option"
    if rows[at][1] != d - under or under and i + 1 < len(rows) and rows[i + 1][1] >= d:   # under an option it is the whole branch
        return -1
    said = 4 if under else 3   # an option by its text, a line by its speaker too
    found = [j for j in (range(at - 1, -1, -1) if SAME[text] < 0 else range(i + 1, len(rows))) if rows[j][2] == rows[at][2] and rows[j][said:] == rows[at][said:]]
    for j in found if under or len(found) == 1 else ():
        within = j < i and (rows[j][0] == key or not under) and all(r[1] >= rows[j][1] + under for r in rows[j + 1:i])
        after = rows[j + 1] if j + 1 < len(rows) else ("", 0, "", "", "")
        follows = under or after[0] == rows[j][0] and after[1] >= rows[j][1]
        if follows and not within and not (after[2] == "act" and after[4] in SAME):
            return j
    return -1


def taken(rows: list) -> list:
    """The page's rows with each 'same as' replaced by the branch it names, looked up from where the page says it. Under an
    option that is one way through it, the first, enough to show the option leads there: its other ways are the other
    option's own scenarios. One met again inside its own branch stays: a way back into itself."""
    to = {i: j for i, r in enumerate(rows) if r[2] == "act" and r[4] in SAME and (j := there(rows, i)) >= 0}
    out = []

    def put(i: int, home: str, key: str, low: int, by: int, inside: tuple, first: bool) -> None:
        """The rows from i on of the section home no less deep than low, each `by` deeper, under the heading key; `first`: one way."""
        menus = {}   # depth -> whether the first option of the menu open there is behind, None where the game picks
        while i < len(rows) and rows[i][0] == home and rows[i][1] >= low:
            _, d, kind, who, text = rows[i]
            menus = {n: v for n, v in menus.items() if n < d or n == d and kind == "option"}
            if i in to and i not in inside:
                j = to[i]
                under = rows[j][2] == "option"
                if under:
                    out[-1] = (*out[-1][:3], (out[-1][3][0], True), out[-1][4])   # played once
                put(j + 1, rows[j][0], key, rows[j][1] + under, d + by - rows[j][1] - under, (*inside, i), first or under)
            else:
                out.append((key, d + by, kind, who, text))
            i += 1
            if kind == "random":
                menus[d] = None
            elif kind == "option" and first and menus.get(d, False) is not None:
                while menus.get(d) and i < len(rows) and rows[i][0] == home and rows[i][1] > d:   # an option after the first is read, never picked
                    i += 1
                menus[d] = True

    for i, r in enumerate(rows):
        if not i or rows[i - 1][0] != r[0]:
            put(i, r[0], r[0], 0, 0, (), False)
    return out


def sections(text: str) -> dict:
    """heading path -> its lines as (depth, kind, speaker, text): kind line | option | box | act | end.
    An option's speaker is (the condition it is shown under or '', whether its branch is another option's)."""
    out, path, flat = {}, [], []
    for raw in NOTES.sub("", text).splitlines():
        if m := re.match(r"(={2,})\s*(.*?)\s*=+\s*$", raw):
            path = path[:len(m[1]) - 2] + [plain(m[2])]
        elif m := re.match(r"(\*+)\s*(.*)$", raw):
            depth, body = len(m[1]), m[2].strip()
            if o := option(body):
                row = (depth, "option", (o[1], False), o[0])
            elif o := re.match(r"\{\{tact\|receives=(?:(?:an?|some|the|\d+)\s+)?\[\[([^\]|#]+)(?:\|[^\]]*)?\]\]\.?\}\}$", body):
                row = (depth, "item", "", o[1].strip()[:1].upper() + o[1].strip()[1:])   # one item, named by its own page
            elif o := re.match(r"\{\{tact\|(.*)\}\}$", body):
                row = (depth, "end" if o[1].strip() == "end" else "act", "", plain(o[1]))
            elif o := template("tbox", body):
                row = (depth, "box", "", o[0][-1])
            elif o := re.match(r"'''(.*?):'''\s*(.*)$", body):
                if "{{overhead" in o[2].lower():
                    continue
                row = (depth, "line", plain(o[1]), plain(o[2]))
            elif body.startswith("{{tcond"):
                row = (depth, "case", "", "")   # what is below is said only in that case: which one holds is the account's state
            elif body.startswith("{{trandom"):
                row = (depth, "random", "", "")   # the options that follow are not a menu: the game picks one
            else:
                continue   # a select title, a note: nothing the client shows as a line
            flat.append(("/".join(path), *row))
    for key, *row in taken(flat):
        out.setdefault(key, []).append(tuple(row))
    return out


def ways(rows: list, i: int = 0, depth: int = 1, menus: tuple = ()) -> list:
    """Every way through rows from i at this depth: a list of ways, each a list of (kind, speaker, text | [options], pick),
    a menu's as `shown` has it. A way that returns to options the transcript has shown ends on them, pick 0: `menus` are those open on the way here,
    each (its options, the one picked). One that continues below goes on with what follows."""
    way = []
    while i < len(rows) and rows[i][0] >= depth:
        d, kind, who, text = rows[i]
        if kind == "act" and text in ("continue", "continues"):
            i += 1
            while i < len(rows) and rows[i][0] >= d:   # what is left of this case is another one
                i += 1
            if d > depth:
                continue
            return [way + [("on", "", "", 0)]]
        if kind == "act" and text in SHOWN:
            back = SHOWN[text]
            straight = i and rows[i - 1][1] == "option" and rows[i - 1][0] < d   # nothing said since the pick
            if straight and text == "previous":   # the menu before
                back = 2
            either = straight and back and text != "previous" and len(menus) > back   # a number counts the menu picked on or not, by transcript, and a menu is there for both
            if len(menus) >= max(back, 1) and not either:
                return [way + [shown(menus[-back][0] if back else menus[0][0])]]
        if kind == "act" and text == "other" and menus:
            return [way + [("others", *shown([o for n, o in enumerate(menus[-1][0], 1) if n != menus[-1][1]])[1:])]]
        if kind == "case":   # the cases side by side: one line each, any of them is said and the way goes on; more, a run writes it
            cases, j = [], i
            while j < len(rows) and (rows[j][0] > d or rows[j][0] == d and rows[j][1] == "case"):
                cases.append([]) if rows[j][0] == d else cases[-1].append(rows[j])
                j += 1
            if len(cases) > 1 and all(len(c) == 1 and c[0][1] in ("line", "box") for c in cases):
                way.append(("any", "", [c[0][1:] for c in cases], 0))
                i = j
                continue
            return [way + [("act", "", "cases", 0)]]
        if kind == "random":   # one way, whichever the game picks: its first line is any of theirs
            picks, j = [], i + 1
            while j < len(rows) and rows[j][0] >= d and (rows[j][0] > d or rows[j][1] == "option"):
                picks.append([]) if rows[j][0] == d else picks[-1].append(rows[j]) if picks else None
                j += 1
            said = [[r for r in p if r[1] != "end"] for p in picks]
            if not picks or not all(p and all(r[1] in ("line", "box") for r in p) for p in said):
                return [way + [("act", "", "random", 0)]]   # a pick that branches: a run writes it
            first = ("any", "", [p[0][1:] for p in said], 0)
            whole = all(len(p) == 1 for p in said) and all(p[-1][1] == "end" for p in picks)
            return [way + [first, ("end", "", "", 0) if whole else ("act", "", "random", 0)]]
        if kind != "option":
            way.append((kind, who, text, 0))
            i += 1
            if kind in ("end", "act", "item"):
                return [way]
            continue
        menu, j = [], i   # the options of one menu: the option rows at this depth up to the next row that is not below one
        while j < len(rows) and rows[j][0] >= d and (rows[j][0] > d or rows[j][1] == "option"):   # d: a menu under a condition is deeper
            if rows[j][0] == d:
                menu.append(((rows[j][3], rows[j][2][0]), j))
            j += 1
        names, out = [t for t, _ in menu], []
        for n, (_, at) in enumerate(menu, 1):
            below = (ways(rows, at + 1, d + 1, menus + ((names, n),)) or [[]])[:1 if rows[at][2][1] else None]
            for b in below:
                on = bool(b) and b[-1][0] == "on"
                b = b[:-1] if on else b
                rest = [] if b and (b[-1][0] in ("end", "act", "item", "others") or b[-1][0] == "options" and not b[-1][3]) else (ways(rows, j, depth, menus) or [[]])[0]
                out.append(way + [shown(names, n)] + b + rest)
        return out
    return [way] if way else []


def around(text: str):
    """What a text says for certain: itself, or what surrounds its placeholders ([player name], [man/woman], a sum the wiki works out), in order."""
    parts = [p.strip() for p in re.split(r"\[(?:[^\[\]]|\[[^\[\]]*\])*\]+|\{\{(?:[^{}]|\{\{[^{}]*\}\})*\}\}", text) if p.strip()]
    return parts if len(parts) > 1 else "".join(parts)


def expect(kind: str, who, text) -> dict:
    if kind == "line":
        return {"type": "player", "text": around(text)} if who == "Player" else {"type": "npc", "speaker": around(who), "text": around(text)}
    if kind in ("options", "others"):   # others, the options left: which numbers they take is the game's
        return {"type": "options", "options": [{**({"option": n} if n and kind == "options" else {}), "text": around(t)} for n, t in text]}
    if kind == "any":   # the game's pick: one of these
        return {"any": [expect(k, w, t) for k, w, t in text]}
    if kind == "end":
        return {"type": "none"}
    return {"text": around(text)}


def steps(npc: str, option: str, way: list) -> tuple:
    """The steps of one way, and what it does at its end that is not a line ('' when it just ends)."""
    out = [{"tool": "interact_npc", "arguments": {"npcName": npc, "option": option}},
           {"tool": "wait_for", "arguments": {"condition": "dialogue", "timeoutMs": 60000}}]
    read, then = "get_dialogue", ""
    for kind, who, text, pick in way:
        if kind == "act":
            then = text
            break
        if kind == "item":   # given as the line before it is read on: it is in the inventory two ticks later
            out += [{"tool": "wait_for", "arguments": {"condition": "ticks", "value": 2}},
                    {"tool": "get_inventory", "arguments": {"inventoryId": 93}, "expect": {"items": [{"name": text}]}}]
            break
        out.append({"tool": read, "expect": expect(kind, who, text)})
        read = "continue_dialogue"
        if kind == "options" and pick:   # the answer of a pick still shows the options: what follows is read two ticks later
            out += [{"tool": "select_option", "arguments": {"option": pick}}, {"tool": "wait_for", "arguments": {"condition": "ticks", "value": 2}}]
            read = "get_dialogue"
    return out, then


def criteria(npc: str, text: str, day: str, option: str = "Talk-to", only=(), starts=None) -> list:
    """starts: {a heading in lower case: the NPC's option it names}: that section is opened by that option."""
    found, out = sections(text), []
    if missing := [s for s in only if not any(k == s or k.endswith("/" + s) for k in found)]:
        raise SystemExit(f"dialogue: Transcript:{npc} has no section {', '.join(missing)}; it has: {', '.join(found)}")
    for name, rows in found.items():
        if only and not any(name == s or name.endswith("/" + s) for s in only):
            continue
        by = (starts or {}).get(name.split("/")[-1].lower(), option)
        for way in ways(rows):
            picks = [t[pick - 1][1] for kind, _, t, pick in way if kind == "options" and pick]
            way = [r for r in way if r[0] != "on"]
            s, then = steps(npc, by, way)
            state = list(dict.fromkeys(x for kind, who, *_ in way if kind in ("options", "others") for x in who))
            slug = re.sub(r"[^a-z0-9]+", "-", " ".join([name.split("/")[-1], *picks]).lower()).strip("-")[:60]
            if n := sum(o["id"] == slug or o["id"].startswith(slug[:57] + "-") and o["id"][58:].isdigit() for o in out):   # two ways of one name: each its own id
                slug = f"{slug[:57]}-{n + 1}"
            out.append({"id": slug, "on": ["admin"],
                        "text": f"{by} on {npc}, {name}" + (f", picking {' then '.join(repr(p) for p in picks)}" if picks else "")
                                + (f", where {', '.join(state)} (add the steps that set it)" if state else "")
                                + ": every line, its speaker and its options as the transcript has them"
                                + (f"; then: {then} (add the step that reads it)" if then else f"; then: {way[-1][2]} is in the inventory" if way and way[-1][0] == "item" else ", to its end"),
                        "source": f"https://oldschool.runescape.wiki/w/Transcript:{npc.replace(' ', '_')} (revision {day}), section {name}",
                        "steps": s, **({"then": then} if then else {}), **({"state": state} if state else {})})
    return out


def run_by(npc: str, opens: str, shops: dict) -> tuple:
    """(the page of the definition's shop a transcript opens, whether the NPC runs it). shops: {page: its owner}. An editor
    can name another NPC's shop of the same stock: only the shop's own page says who runs it."""
    page = next((p for p in (opens, opens + ".") if p in shops), "")
    return page, bool(page and npc) and (shops[page] or "").lower() == npc.lower()


def stops(text: str, npc: str = "", shops=None, starts=None) -> tuple:
    """How many ways a transcript has, and what of them a run completes: kind -> how many. `state`: a section under a
    heading of its own (a subsection, overhead lines, any but the Standard dialogue or one without a name) starts from a state or an act its heading names, not from Talk-to, and a way past a menu with an option
    under a condition needs that condition held or not; `random`: the game picks the way, no
    option does, and its picks branch or say more than a line; `cases`: what is said depends on a condition, and a case
    says more than one line; the others are what a way ends in that no generated step
    reads, a shop the NPC does not run (`shops`: {page: its owner}) among them. A section whose heading is another option of the NPC (`starts`) is opened by it, and is no state."""
    rows, out = criteria("", text, "", starts=starts), {}
    for r in rows:
        then, where = r.get("then", ""), r["source"].split(", section ", 1)[-1]
        named = where.split("/")[-1].lower() in (starts or {})
        if r.get("state") or not named and where not in ("", "Dialogue", "Standard dialogue"):   # the author's
            out["state"] = out.get("state", 0) + 1
            continue
        if then in ("random", "cases"):
            out[then] = out.get(then, 0) + 1
            continue
        m = re.match(r"(opens2?|receives|gives)=(.*)", then)
        kind = ("" if not then or m and m[1] == "opens" and run_by(npc, m[2].strip(), shops or {})[1] else "opens" if m and m[1].startswith("opens") else m[1] if m
                else "returns" if then in RETURNS else "members" if then == "members" else "other")
        if kind:
            out[kind] = out.get(kind, 0) + 1
    return len(rows), out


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
