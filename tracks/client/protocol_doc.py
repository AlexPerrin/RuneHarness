"""docs/protocol/<build>.md from a revision's protmap tables (~/osrs-plugins-reverse/protmap/<rev>/) and its predecessor's:
python3 tracks/client/protocol_doc.py <build> <protmap dir> [<previous build> <previous protmap dir>] > docs/protocol/<build>.md"""
import json, os, sys
from pathlib import Path
from collections import Counter


def rows(d):
    """{(side, prot): (opcode, size, identified)} of a protmap mapping.tsv; dead opcodes (OP_<n>) carry no prot."""
    out = {}
    for line in Path(d, "mapping.tsv").read_text().splitlines(True):
        f = line.rstrip("\n").split("\t")
        if line.startswith("#") or len(f) < 5 or f[2] == f"OP_{f[1]}":
            continue
        out[(f[0], f[2])] = (int(f[1]), int(f[3]), f[4])
    return out


def diff(cur, prev) -> list:
    """The protocol change from prev to cur, per side: prots added, removed, resized, and how the opcodes moved."""
    out = []
    for side, name in (("s2c", "Server->client"), ("c2s", "Client->server")):
        c = {p: v for (s, p), v in cur.items() if s == side}
        b = {p: v for (s, p), v in prev.items() if s == side}
        both = sorted(c.keys() & b.keys())
        kept = sum(c[p][0] == b[p][0] for p in both)
        shift = Counter((c[p][0] - b[p][0]) for p in both).most_common(1)
        out += [f"### {name}", "",
                f"- {len(both)} prots in both; {kept} keep their opcode, {len(both) - kept} move"
                + (f" (most common shift {shift[0][0]:+d}, {shift[0][1]} prots)" if shift and kept < len(both) else ""),
                "- added: " + (", ".join(f"{p} ({c[p][0]}, size {c[p][1]})" for p in sorted(c.keys() - b.keys())) or "none"),
                "- removed: " + (", ".join(f"{p} (was {b[p][0]})" for p in sorted(b.keys() - c.keys())) or "none"),
                "- resized: " + (", ".join(f"{p} {b[p][1]} -> {c[p][1]}" for p in both if c[p][1] != b[p][1]) or "none"), ""]
    return out


def doc(build, d, prev_build=None, prev_d=None) -> str:
    cur, anchors = rows(d), json.loads(Path(d, "anchors.json").read_text())
    how = Counter(v[2] for v in cur.values())
    out = [f"# Android protocol, official build {build}", "",
           f"Build {build}, revision {anchors.get('revision') or os.path.basename(os.path.normpath(d)).split('.')[0].rstrip('r')}, from `{anchors['so']}` (dispatcher {anchors['dispatcher']}), "
           f"protmap tables `{d.replace(os.path.expanduser('~'), '~', 1)}` (the RSProt android module's mapping). "
           + ", ".join(f"{n} {k}" for k, n in how.most_common()) + ".", "",
           f"## Change from {prev_build}" if prev_build else "## Change from the previous build", ""]
    out += diff(cur, rows(prev_d)) if prev_d else ["No earlier build mapped: the bootstrap.", ""]
    tables = Path(d, "mapping.md").read_text().split("\n", 1)[1].replace("\n## ", "\n## Tables: ", 2)   # drop its title
    return "\n".join(out) + "\n" + tables.lstrip("\n").rstrip("\n") + "\n"


if __name__ == "__main__":
    sys.stdout.write(doc(*sys.argv[1:]))
