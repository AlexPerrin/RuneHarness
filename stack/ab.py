#!/usr/bin/env python3
"""A replay beside the official game (docs/ARCHITECTURE.md "Stack"): what our server sends after an option is used, against
what RSProx recordings show the official server send after the same option. Both are RSProx transcripts, ours decoded from
the replay's own desktop.

A window is what follows the option until the player's next act, a walk elsewhere included; one a walk ends before
anything came of the option is no window. What is compared is what an interaction causes and a
client revision does not renumber: the interfaces opened, the inventories sent, the scripts run, the sounds played, and
the events an interface is given. The clocks, other players and the scene are in every window and say nothing; a component's
number and where an interface is attached differ between the recording's revision and ours; what is closed depends on what
was open. Missing: what every official window holds and ours does not. Extra: what ours holds and no official window does.
"""
import re

ACT = re.compile(r"\s+\[(op(npc|loc|obj|held|player)\w*|if_button\w*|resume_\w+|move_\w+)\]")   # a walk elsewhere ends it too
NAMED = re.compile(r"[A-Za-z_][\w:.\-]* \((-?\d+(?::-?\d+)?)\)")   # a name the decoder knew, and its number: `shopmain (300)`
TITLED = re.compile(r"[^\s,=(\[][^,=()\[]* \(id=(-?\d+)\)")        # the same in a later decoder: `Iffie (id=2899)`
FACTS = (("if_opensub", r"\bid=(-?\d+), type=(\w+)", "opens interface {} as {}"), ("if_opentop", r"\bid=(-?\d+)", "opens top interface {}"),
         ("update_inv_full", r"\bid=(-?\d+)", "sends inventory {}"), ("runclientscript", r"\bid=(-?\d+)", "runs script {}"),
         ("synth_sound", r"\bid=(-?\d+)", "plays sound {}"), ("if_setevents", r"com=(-?\d+):-?\d+.*events=\[([^\]]*)\]", "gives interface {} the events {}"))


def plain(line: str) -> str:
    return TITLED.sub(r"id=\1", NAMED.sub(r"\1", line)).replace("id=id=", "id=")


def windows(text: str, kind: str, n: str, id: str) -> list:
    """What each window after option n on the npc or loc of that number holds."""
    out, at = [], None
    for line in text.splitlines():
        line = plain(line)
        if ACT.match(line):
            if at is not None and not at and re.match(r"\s+\[move_", line):
                out.pop()   # walked away from before anything came of it: the option never took place there
            at = None
            if re.match(rf"\s+\[op{kind}{n}_v\d+\] .*\bid={id}\b", line):
                at = set()
                out.append(at)
        elif at is not None and (m := re.match(r"\s+\[(\w+?)(_v\d+)?\] ", line)):
            for packet, shape, says in FACTS:
                if m[1] == packet and (f := re.search(shape, line)):
                    at.add(says.format(*f.groups()))
    return out


def number(texts: list, kind: str, n: str, symbol: str) -> str:
    for t in texts:
        if m := re.search(rf"\[op{kind}{n}_v\d+\] .*\bid={symbol} \((\d+)\)", t):
            return m[1]
    return ""


def compare(ours: list, official: list, op: str) -> list:
    """What differs after `npc.<symbol>:op<n>`; [] when it is the same. A replay whose own recording does not show the
    option the recordings show was not compared, and says so. None: the recordings show the option only walked away from,
    which is no sighting of what it does."""
    (kind, symbol), n = op.split(":")[0].split("."), op[-1]
    id = number(official, kind, n, symbol)
    theirs = [w for t in official for w in windows(t, kind, n, id)] if id else []
    mine = [w for t in ours for w in windows(t, kind, n, id)] if id else []
    if not theirs:
        return None if id else ["the recordings named do not show the option: the definition is stale, `hd define`"]
    if not mine:
        return ["the replay's own recording does not show the option: nothing was compared"]
    always, ever = set.intersection(*theirs), set.union(*theirs)
    return [f"the official game {x}" for x in sorted(always - mine[0])] + [f"ours alone {x}" for x in sorted(mine[0] - ever)]
