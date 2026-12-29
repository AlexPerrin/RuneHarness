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
"""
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
