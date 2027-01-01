#!/usr/bin/env python3
"""A replay beside the official game (docs/ARCHITECTURE.md "Stack"): what our server sends after an option is used and after
each act that follows it, against what RSProx recordings show the official server send after the same act. Both are RSProx
transcripts, ours decoded from the replay's own desktop.

What follows an option is the player's acts up to the next option, walk elsewhere or command: a page continued, a choice, a
purchase, a close. The same act is the one made on the same page (its words, the player's own name aside), or with the same
item of the same interface; a button that is neither is known by its component. A window is what follows an act until the next
one. An option left for a walk or another option before anything came of it is no window, nor is an act another followed
before the server's next tick could answer it, nor that other, whose window holds both answers.

What is compared is what an interaction causes and a client revision does not renumber: the interfaces opened, the
inventories sent, the scripts run, the sounds played, and the events an interface is given. The clocks, other players and the
scene are in every window and say nothing; a component's number and where an interface is attached differ between the
recording's revision and ours; what is closed depends on what was open. A script, a sound or an inventory that a recording
also shows after a mere walk comes on its own there (a timer, the music, a fight): no act is said to cause it.
Missing: what every official window of the act holds and ours does not. Extra: what ours holds and no official window does.

Whatever was done to get there, what our server says and shows is also held to every recording at once, by unlike(). Words the
official game is recorded saying are said as it says them: their capitals, punctuation and line breaks, as the same kind of
message or box, with the same speaker and expression, and an item box's zoom; what an npc, or the player to it, says or chooses is
held to the recordings of a talk with that npc alone, as another says the same words its own way. And of what one tick
holds, what the official game always sends with a message or an animation is sent with ours.
"""
import collections
import glob
import os
import re
import subprocess

ACT = re.compile(r"\s+\[(op(?:npc|loc|obj|held|player)\w*?|if_button\w*?|resume_\w+?|move_\w+?|close_modal|client_cheat)(?:_v\d+)?\]\s*(.*)")
READ = re.compile(r"\[\d+\]|\s+\[(?:op|if_button|resume_|move_|close_modal|client_cheat|if_open|if_set(?:events|text)|update_inv|runclientscript|synth_sound)")
NAMED = re.compile(r"[A-Za-z_][\w:.\-]* \((-?\d+(?::-?\d+)?)\)")   # a name the decoder knew, and its number: `shopmain (300)`
TITLED = re.compile(r"[^\s,=(\[][^,=()\[]* \(id=(-?\d+)\)")        # the same in a later decoder: `Iffie (id=2899)`
FACTS = (("if_opensub", r"\bid=(-?\d+), type=(\w+)", "opens interface {} as {}"), ("if_opentop", r"\bid=(-?\d+)", "opens top interface {}"),
         ("update_inv_full", r"\bid=(-?\d+)", "sends inventory {}"), ("update_inv_partial", r"\bid=(-?\d+)", "sends inventory {}"),
         ("runclientscript", r"\bid=(-?\d+)", "runs script {}"), ("synth_sound", r"\bid=(-?\d+)", "plays sound {}"),
         ("if_setevents", r"com=(-?\d+):-?\d+.*events=\[([^\]]*)\]", "gives interface {} the events {}"))
BOX = {"231": "a line of an npc", "217": "a line of the player", "229": "a message box", "193": "an item box", "11": "a box of two items", "219": "a menu"}   # the chatbox's interfaces
TALK = {BOX["231"], BOX["217"], BOX["219"]}   # what is said in a talk with an npc: the other boxes are the game's own words, whoever is by
SAID = ("gamemessage", "spam", "mesbox", "engine", "broadcast")   # the messages of the game: the rest are players'
LINES = r"^local player index|^\s+\[(message_game|if_opensub|if_closesub|if_settext|if_setanim|if_setobject|runclientscript|server_tick_end|npc_info\w*|synth_sound|sound_area|sequence|spotanim)(_v[0-9]+)?\]|^ {8}\[\w+\] player=\(index="
NUMBER = re.compile(r"\d+(?:,\d{3})*")
WORDS = 5   # fewer are said by anyone to anyone: "What can I do for you?" is the shortest the recordings show both ways
SHOWN = 3, 5   # the recordings and the ticks that show what goes together
ALONE = ("sends inventory", "runs script", "plays sound")   # what also comes with no act; an interface opened is always an answer


def plain(line: str) -> str:
    return TITLED.sub(r"id=\1", NAMED.sub(r"\1", line)).replace("id=id=", "id=")


def player(text: str) -> str:
    """The name of the player whose recording it is."""
    i = re.search(r"^local player index: (\d+)", text, re.M)
    m = i and re.search(rf"player=\(index={i[1]}, name=([^,]+),", text)
    return m[1] if m else ""


def same(packet: str, said: str, page: list, buttons: list) -> str:
    """What makes an act on an interface the same one in another recording, at another revision."""
    if packet == "close_modal":
        return f"closing \"{' / '.join(page)}\""
    if packet == "resume_pausebutton":
        com, _, sub = said.partition(", ")
        com = com.removeprefix("com=")
        nth = buttons.index(com) + 1 if com in buttons else com   # its place among the page's own: the number moves with the revision
        return f"button {nth}{f' ({sub})' if sub else ''} of \"{' / '.join(page)}\""
    if packet.startswith("resume_"):
        return f"{packet} {said} on \"{' / '.join(page)}\""
    if re.search(r"\bobj=\d", said):   # the item says which; its slot and the component say where it lies
        said = re.sub(r"(com=-?\d+):-?\d+", r"\1", re.sub(r", sub=-?\d+", "", said))
    return f"{packet} {said}"


def acts(text: str, kind: str, id: str) -> tuple:
    """The acts on the npc or loc of that number, [(the option's n, the act, what its window holds)], an option used being the
    act `op<n>`; and what comes on its own in this recording."""
    made, alone, me = [], set(), player(text)   # made: [n, the act, what its window holds, the tick it is in, the ticks and the act that ended it]
    n, held, tick = "", None, 0   # the option the acts follow; what the open window holds; the tick read
    page, modal, buttons = [], "", []    # what the interface opened last says, and its buttons that continue
    for line in text.splitlines():
        if not READ.match(line):
            continue
        if line[0] == "[":
            tick += 1
            continue
        line = plain(line)
        if m := ACT.match(line):
            packet, said = m[1], m[2].strip()
            walk, option = packet.startswith("move_"), packet.startswith("op")
            if made and made[-1][2] is held:
                made[-1][4:] = tick - made[-1][3], walk or option
            held = None
            if walk or option or packet == "client_cheat":
                o = re.match(rf"\s+\[op{kind}(\d)_v\d+\] .*\bid={id}\b", line)
                n, page, modal, buttons = o[1] if o else "", [], "", []
                held = alone if walk else None
            if n:
                held = set()
                made.append([n, f"op{n}" if option else same(packet, said, page, buttons), held, tick, None, False])
            continue
        packet = re.match(r"\s+\[(\w+?)(?:_v\d+)?\]", line)[1]
        if packet == "if_opensub" and (m := re.search(r"\bid=(-?\d+), type=modal", line)):
            page, modal, buttons = [], m[1], []
        elif n and (packet == "runclientscript" or packet == "if_settext" and re.search(rf"com={modal}:", line)):
            page += [" ".join((s.replace(me, "<player>") if me else s).replace("<br>", " ").split()) for s in re.findall(r'"([^"]*)"', line)]
        elif packet == "if_setevents" and "PAUSEBUTTON" in line and (m := re.search(rf"com=({modal}:\d+)", line)):
            buttons.append(m[1])
        if held is not None:
            for name, shape, says in FACTS:
                if packet == name and (f := re.search(shape, line)):
                    held.add(says.format(*f.groups()))
    alone = {x for x in alone if x.startswith(ALONE)}
    out, mixed = [], False   # mixed: the answer to the act before is in this act's window
    for n, act, held, _, ticks, left in made:
        empty, option = not held - alone, act == f"op{n}"
        unanswered = not option and empty and ticks is not None and ticks < 2   # the server answers an act in the tick it is read in or the next
        if not (unanswered or option and empty and left or mixed and not option):
            out.append((n, act, held))
        mixed = unanswered
    return out, alone


def number(text: str, kind: str, n: str, symbol: str) -> str:
    m = re.search(rf"\[op{kind}{n}_v\d+\] .*\bid={symbol} \((\d+)\)", text)
    return m[1] if m else ""


def recordings(folder: str, ids: list, op: str) -> list:
    """The files of the recordings named, which show the option, then of every other that shows any option of the same npc or
    loc used, by its number: what follows one option is also reached by another."""
    (kind, symbol), n = op.split(":")[0].split("."), op[-1]
    named = [p for i in ids if os.path.exists(p := os.path.join(folder, i + ".txt"))]
    id = next((x for p in named if (x := number(open(p, errors="replace").read(), kind, n, symbol))), "")
    if not id:
        return named
    every = [p for p in glob.glob(os.path.join(folder, "*.txt")) if re.fullmatch(r"\d+\.txt", os.path.basename(p))]
    r = subprocess.run(["grep", "-lE", rf"^\s+\[op{kind}[0-9]_v[0-9]+\] .*(\(id={id}\)|id=[A-Za-z0-9_]+ \({id}\))", "--", *every], capture_output=True, text=True)
    return named + sorted(set(r.stdout.split("\n")) - {"", *named}, key=lambda p: (len(p), p))


def words(text: str) -> str:
    """What a text says, however it is written: no tag, capital, punctuation or number."""
    return " ".join(re.findall(r"[a-z0-9§]+", NUMBER.sub("0", re.sub(r"<[^<>]*>", "", text.replace("<br>", " "))).lower().replace("'", "")))


def alike(a: str, b: str) -> bool:
    """Two texts of the same words are written alike: a number is any, but for the commas of a thousand."""
    a, b = (re.sub(r"<(?!br>)[^<>]*>", "", x).strip() for x in (a, b))
    return NUMBER.sub("0", a) == NUMBER.sub("0", b) and not any(len(x) > 3 < len(y) and ("," in x) != ("," in y) for x, y in zip(NUMBER.findall(a), NUMBER.findall(b)))


def sent(text: str) -> tuple:
    """(what is said: {(its place, its kind, the text, the npc it is of (its words' speaker; of what the player says or chooses, who spoke last before it in that talk, or first after it), the expression, the items)}, what each tick holds together: [{fact: how it reads}])"""
    me, index = player(text), re.search(r"^local player index: (\d+)", text, re.M)
    mine, own, box, group, talk, over = f"player=(index={index[1]}," if index else "\n", False, None, "", [], False
    said, ticks, now = set(), [], {}

    def close():
        if box and box[2]:
            talk.append(box)

    def end():
        who = next((b[3] for b in talk if b[3]), "")
        for place, kind, what, speaker, *more in talk:
            who = speaker or who
            said.add((place, kind, what, who if kind in TALK else "", *more))
        talk.clear()
    for line in text.splitlines():
        m = re.match(r"(\s+)\[(\w+?)(?:_v\d+)?\] ?(.*)", line)
        if not m:
            continue
        depth, packet, rest = len(m[1]), m[2], plain(m[3])
        own = mine in rest if depth == 8 else own and depth > 8
        id = re.search(r"\bid=(-?\d+)", rest)
        if packet == "server_tick_end":
            close()
            if over:   # closed, and no page after it in that tick
                end()
            ticks.append(now)
            now, box, over = {}, None, False
        elif packet == "message_game" and (x := re.match(r'type=(\w+),.*?message="(.*)"$', rest)) and x[1] in SAID:
            what = x[2].replace(me, "§") if me else x[2]
            said.add(("message", x[1], what, "", "", ()))
            if len(words(what).split()) >= WORDS:
                now["message", words(what)] = f'the message "{what}"'
        elif packet in ("synth_sound", "sound_area") and id:
            now["sound", id[1]] = f"sound {id[1]}"
        elif packet in ("sequence", "spotanim") and depth == 12 and own and id and id[1] != "-1":
            now[packet, id[1]] = f"{'animation' if packet == 'sequence' else 'spotanim'} {id[1]}"
        elif packet == "if_opensub" and "type=modal" in rest and id:
            close()
            group, over = id[1], over and id[1] not in BOX
            box = ["box", BOX[group], "", "", "", ()] if group in BOX else None
        elif packet == "if_closesub" and id and id[1] in BOX:
            over = True
        elif box and packet == "if_settext" and (x := re.search(rf'com={group}:(\d+), text="(.*)"$', rest)):
            if x[1] == "4" and group in ("231", "217"):   # the speaker's name: an npc has a head for each form it takes
                box[3] = words(x[2]) if group == "231" else ""
            elif x[2] != "Click here to continue":
                box[2] += ("|" if box[2] else "") + (x[2].replace(me, "§") if me else x[2])
        elif box and packet == "if_setanim":
            box[4] = id[1]
        elif box and packet == "if_setobject" and (x := re.search(r"zoomorcount=(-?\d+)", rest)):
            box[5] += (id[1], x[1]),
        elif box and group == "219" and packet == "runclientscript" and id[1] == "58":
            box[2] = "|".join(re.findall(r'"([^"]*)"', rest))
    end()
    return said, ticks


def official(folder: str) -> tuple:
    """What every recording in the folder says and sends together: ({words: [(recording, what is said)]}, {fact: {recording: [its ticks, {another: those it is in too}]}})."""
    texts, goes = collections.defaultdict(list), collections.defaultdict(dict)
    for p in sorted(glob.glob(os.path.join(folder, "*.txt"))):
        if not re.fullmatch(r"\d+\.txt", name := os.path.basename(p)):
            continue
        said, ticks = sent(subprocess.run(["grep", "-aE", LINES, p], capture_output=True, text=True, errors="replace").stdout)
        for x in said:
            texts[words(x[2])].append((name[:-4], x))
        for tick in ticks:
            for fact in tick:
                if fact[0] != "sound":
                    seen = goes[fact].setdefault(name[:-4], [0, collections.Counter()])
                    seen[0] += 1
                    seen[1].update(x for x in tick if x != fact)
    return texts, goes


def unlike(ours: str, theirs: tuple) -> tuple:
    """(what our server said or sent another way than every recording that shows it, as what official() made of them; the texts it said of WORDS words or more; those of them
    a recording has, which alone were held to one). What is said in a talk is had by a recording of a talk with the same npc alone: another's words are its own.
    Told from the recordings themselves, each held to all the others: see the numbers in docs/ARCHITECTURE.md "Stack"."""
    (said, ticks), (texts, goes), out, told, held = sent(ours), theirs, [], set(), set()
    for x in sorted(x for x in said if len(words(x[2]).split()) >= WORDS):
        same = [(id, y) for id, y in texts.get(words(x[2]), ()) if x[3] == y[3] or not {x[1], y[1]} <= TALK]
        told.add(x[:4])
        held |= {x[:4]} if same else set()

        def differs(what, mine, rows, like=lambda a, b: a == b):
            """rows: (recording, its form) of those that show it."""
            if rows and not any(like(mine, form) for _, form in rows):
                shown = dict(reversed([(form, id) for id, form in rows]))
                out.append(f'"{x[2]}" {what(mine)}, the official game\'s {" or ".join(what(f) for f in list(shown)[:3])} (rsprox {", ".join(list(shown.values())[:3])})')
        differs(lambda f: f"is {f if f in BOX.values() else 'a message of the chat'}", x[1] if x[0] == "box" else "", [(id, y[1] if y[0] == "box" else "") for id, y in same])
        if x[0] == "message":
            differs(lambda f: f"is of type {f}", x[1], [(id, y[1]) for id, y in same if y[0] == "message"])
        if "§" not in x[2]:   # the length of a name moves the line breaks
            differs(lambda f: f'is written "{f}"', x[2], [(id, y[2]) for id, y in same], alike)
        if x[4]:
            differs(lambda f: f"is said with expression {f}", x[4], [(id, y[4]) for id, y in same if y[4] and y[1] == x[1] and y[3] == x[3]])
        if x[5]:
            differs(lambda f: f"has the zoom {', '.join(z for _, z in f)}", x[5], [(id, y[5]) for id, y in same if [i for i, _ in y[5]] == [i for i, _ in x[5]]])
    recordings, times = SHOWN
    for tick in ticks:
        for fact, reads in tick.items():
            seen = goes.get(fact, {})
            total = sum(n for n, _ in seen.values())
            if len(seen) < recordings or total < times:
                continue
            for other in set.intersection(*(set(also) for _, also in seen.values())):
                if other not in tick and (other[0] == "sound") == (fact[0] == "message") and other[0] != "message" and sum(also[other] for _, also in seen.values()) == total:
                    out.append(f"{reads} comes without {'animation' if other[0] == 'sequence' else other[0]} {other[1]}, which the official game sends with it in each of {total} ticks (rsprox {', '.join(list(seen)[:3])})")
    return list(dict.fromkeys(out)), told, held


def early(text: str) -> str:
    """The first loot tracker script sent before the inventory it lists what came to, in one tick, or ''. The official recordings
    have the two in 1,501 ticks, the script last in each; a client's own history does not keep their order."""
    script = ""
    for line in text.splitlines():
        if line.startswith("["):
            script = ""
        elif m := re.match(r"\s+\[runclientscript\] id=(?:[^,]*\()?(719[1-8])\b", line):
            script = script or m[1]
        elif script and re.match(r"\s+\[update_inv_\w+\].*\bid=(?:inv \()?93\b", line):
            return f"script {script} is sent before the inventory of its tick"
    return ""


def compare(ours: list, official, op: str) -> tuple:
    """What differs after `npc.<symbol>:op<n>` and after each act that follows it, [] when nothing does; and what was compared.
    A replay whose own recording does not show the option the recordings show was not compared, and says so. None: the
    recordings show the option only walked away from, which is no sighting of what it does."""
    (kind, symbol), n = op.split(":")[0].split("."), op[-1]
    id, theirs, alone = "", {}, set()
    for text in official:   # read one at a time: a recording is some 20 MB
        id = id or number(text, kind, n, symbol)
        if id:
            seen, own = acts(text, kind, id)
            alone |= own
            for _, act, held in seen:
                theirs.setdefault(act, []).append((held, own))
    if not id:
        return ["the recordings named do not show the option: the definition is stale, `hd define`"], ""
    if f"op{n}" not in theirs:
        return None, f"{op} only walked away from"
    mine = {}
    for text in ours:
        seen, own = acts(text, kind, id)
        alone |= own
        for opened, act, held in seen:
            if opened == n:
                mine.setdefault(act, []).append(held)
    if f"op{n}" not in mine:
        return ["the replay's own recording does not show the option: nothing was compared"], ""
    why, both = [], [a for a in mine if a in theirs]
    for act in both:
        always = set.intersection(*(held - own for held, own in theirs[act]))
        ever = set.union(alone, *(held for held, _ in theirs[act]))
        differ = {f"the official game {x}" for held in mine[act] for x in always - held} | {f"ours alone {x}" for held in mine[act] for x in held - ever}
        why += [("" if act == f"op{n}" else f"then {act}: ") + x for x in sorted(differ, reverse=True)]
    return why, f"{op} and {len(both) - 1} of the {len(mine) - 1} acts that follow it"
