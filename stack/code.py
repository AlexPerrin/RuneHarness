#!/usr/bin/env python3
"""What the server's code at $HD_LIVE names (docs/ARCHITECTURE.md "The definition"): every `npc.<symbol>` and `loc.<symbol>` it
mentions, `<symbol>:op<n>` for every option it registers a handler of (`onOpNpc1("npc.x")`), and `<symbol>@x,y,plane`
for every tile its spawn files put an NPC on. One read of the tree,
nothing built and nothing run. A handler given its target by a typed reference and not by its name is not seen: the symbol
is then only mentioned, where it is at all.

  stack/code.py      run in the server's clone; prints one per line
"""
import os
import re
import subprocess
import sys


def main() -> int:
    grep = lambda pattern: subprocess.run(["git", "grep", "-o", "-h", "-E", pattern, os.environ["HD_LIVE"], "--", "content", "api"], capture_output=True, text=True).stdout.split("\n")
    out = set(grep(r"\b(npc|loc)\.[a-z0-9_]+"))
    for line in grep(r'onOp(Npc|Loc)[0-9]\("(npc|loc)\.[a-z0-9_]+'):
        if m := re.fullmatch(r'onOp(?:Npc|Loc)(\d)\("(.+)', line):
            out.add(f"{m[2]}:op{m[1]}")
    spawns = subprocess.run(["git", "grep", "-h", "-A1", "-E", r'^npc = "npc\.', os.environ["HD_LIVE"], "--", ".data/raw-cache/map/npcs"], capture_output=True, text=True).stdout
    for m in re.finditer(r'npc = "(npc\.[a-z0-9_]+)"\ncoords = "(\d+)_(\d+)_(\d+)_(\d+)_(\d+)"', spawns):   # plane_regionx_regiony_x_y
        out.add(f"{m[1]}@{int(m[3]) * 64 + int(m[5])},{int(m[4]) * 64 + int(m[6])},{m[2]}")
    print("\n".join(sorted(out - {""})))
    return 0


if __name__ == "__main__":
    sys.exit(main())
