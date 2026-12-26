#!/usr/bin/env python3
"""How the harness performs against the pyramid (docs/PRD.md T7): outside the loop, reads only.

  kpi.py [--last N | --since <ISO time>] [--json]

Per run: its minutes, its tokens (from its transcript) and what it did to validate, by layer. Per change: who found each
failure. Then the prose every run is given, and how many runs read each part.
  check    a deterministic check: land.py --check, ./check            replay   scenarios replayed by a program
  play     devtools calls made by hand                                source   the wiki, the cache, the recordings
  judged   criteria an agent had to judge (prose)                     replayed criteria that carry their steps
  goal moved   criteria added, waived or rewritten by an answer after they were first written
"""
import argparse
import collections
import datetime
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import facts  # noqa: E402
import store  # noqa: E402

BASH = (("land", r"land\.py\s+(?!.*--check)[\w.-]+"), ("check", r"land\.py\b.*--check|(?:^|[\s;&|])\./check\b"), ("replay", r"stack/(?:verify|replay)\.py(?!.*--read)"),
        ("up", r"stack/(?:server|desktop|mobile)\.py\s+(?:up|start|resume)"), ("source", r"rsprox|recordings"), ("hd", r"\bhd(?:\.py)?\s+\w"), ("commit", r"\bgit\b.*\bcommit\b"))
WEIGHT = {"input_tokens": 1, "cache_creation_input_tokens": 1.25, "cache_read_input_tokens": 0.1, "output_tokens": 5}   # what a token costs, in input tokens


def of_tool(name: str, given: dict) -> str:
    if name == "Bash":
        return next((k for k, rx in BASH if re.search(rx, given.get("command", ""))), "shell")
    if name.startswith("mcp__osrs-devtools"):
        return "play"
    if name.startswith("mcp__osrs-mcp"):
        return "source"
    return {"Edit": "edit", "Write": "edit", "Read": "read", "Grep": "read", "Glob": "read", "Skill": "skill", "Agent": "reader"}.get(name, "")


def transcript(path: str) -> dict:
    """Tokens (each API message once), calls by kind, and the prose files the run read."""
    usage, calls, prose = {}, collections.Counter(), collections.Counter()
    try:
        lines = open(path, errors="replace")
    except OSError:
        return {"tokens": {}, "calls": {}, "prose": {}, "turns": 0}
    for line in lines:
        try:
            m = json.loads(line).get("message") or {}
        except ValueError:
            continue
        if m.get("role") != "assistant":
            continue
        if m.get("id") and m.get("usage"):
            usage[m["id"]] = m["usage"]
        for b in m.get("content") or []:
            if isinstance(b, dict) and b.get("type") == "tool_use":
                given = b.get("input") or {}
                if kind := of_tool(b["name"], given):
                    calls[kind] += 1
                text = given.get("command", "") + given.get("file_path", "") + (f".claude/skills/{given['skill']}/SKILL.md" if b["name"] == "Skill" else "")
                for f in set(re.findall(r"(tracks/[\w-]+/track\.md|\.claude/skills/[\w-]+/SKILL\.md|docs/\w+\.md|CLAUDE\.md)", text)):
                    prose[f] += 1
    tokens = {k: sum(u.get(k, 0) for u in usage.values()) for k in WEIGHT}
    return {"tokens": tokens, "calls": dict(calls), "prose": dict(prose), "turns": len(usage)}


def minutes(a: str, b: str) -> float:
    return round((datetime.datetime.fromisoformat(b) - datetime.datetime.fromisoformat(a)).total_seconds() / 60, 1) if a and b else 0.0


def steps(since: float) -> list:
    try:
        return [s for s in map(json.loads, open(os.path.join(store.STATE, "steps.jsonl"))) if s["at"] >= since]
    except OSError:
        return []


def report(rows: list) -> dict:
    cfg = facts.config()
    all = facts.changes(cfg)
    runs = []
    for r in rows:
        t = transcript(r["transcript"])
        runs.append({"id": r["id"], "change": r["change"], "role": r["role"], "mode": r["mode"], "minutes": minutes(r["started_at"], r["ended_at"]), "end": r["record"] or r["end_kind"] or "live",
                     "cost": round(sum(t["tokens"].get(k, 0) * w for k, w in WEIGHT.items())), **t})
    first = min((datetime.datetime.fromisoformat(r["started_at"]).timestamp() for r in rows), default=0)
    machine, changes = steps(first), {}
    for slug in dict.fromkeys(r["change"] for r in runs):
        mine, c = [r for r in runs if r["change"] == slug], all.get(slug)
        ms = [s for s in machine if s["name"].split("-", 1)[-1] == slug]
        found = collections.Counter()
        for v in facts.verdicts(c) if c else ():
            for x in v.data["rows"]:
                if not x["ok"]:
                    found["qa" if v.data["by"] == "qa" else "replay" if x["id"].startswith(("scenario", "replay")) else "check"] += 1
        for s in ms:
            if s["result"] == "refused" and s["name"].startswith("check-"):   # before the ready mark: the dev's own loop
                found[s["step"]] += len(s.get("rules", [])) or 1
        moved = collections.Counter(o["effect"].split()[0] for a in (c.asks if c else ()) for o in a["options"] if o["id"] == a.get("answer") and o.get("effect", "").split()[:1] in (["add"], ["waive"], ["accept-difference"], ["correct"]))
        changes[slug] = {
            "goal_moved": dict(moved),
            "runs": len(mine), "agent_minutes": round(sum(r["minutes"] for r in mine), 1), "cost": sum(r["cost"] for r in mine),
            "wall_minutes": minutes(min(r["started_at"] for r in rows if r["change"] == slug), max((r["ended_at"] or "") for r in rows if r["change"] == slug)),
            "replayed": sum(1 for x in c.criteria if x.get("steps")) if c else 0, "judged": sum(1 for x in c.criteria if not x.get("steps")) if c else 0,
            "machine_minutes": {k: round(sum(s["seconds"] for s in ms if s["step"] == k) / 60, 1) for k in ("check", "replay")},
            "machine_runs": dict(collections.Counter(f"{s['step']} {s['result']}" for s in ms)), "failures_found_by": dict(found), "landed": bool(c and not c.members and facts.landing(cfg, c))}
    read = collections.Counter(f for r in runs for f in {*r["prose"], f".claude/agents/{r['role']}.md"})   # its role's definition is given to every run
    prose = {}
    for f in sorted({*read, *(os.path.relpath(os.path.join(d, n), store.ROOT) for top in (".claude/agents", ".claude/skills", "tracks") for d, _, ns in os.walk(os.path.join(store.ROOT, top)) for n in ns if n.endswith(".md"))}):
        try:
            prose[f] = {"words": len(open(os.path.join(store.ROOT, f)).read().split()), "runs_read": read.get(f, 0)}
        except OSError:
            pass
    return {"runs": runs, "changes": changes, "prose": prose}


def show(rep: dict) -> None:
    k = lambda n: f"{n / 1000:.0f}k"
    print("run  change                          mode      min   fresh   cached  output    cost  check replay play source  ended")
    for r in rep["runs"]:
        t, c = r["tokens"], r["calls"]
        print(f"{r['id']:<4} {r['change'][:30]:30}  {r['mode']:8} {r['minutes']:5.1f} {k(t.get('input_tokens', 0) + t.get('cache_creation_input_tokens', 0)):>7} {k(t.get('cache_read_input_tokens', 0)):>8} {k(t.get('output_tokens', 0)):>7} {k(r['cost']):>7}"
              f"  {c.get('check', 0):5} {c.get('replay', 0):6} {c.get('play', 0):4} {c.get('source', 0):6}   {r['end'].split(': ')[-1][:24]}")
    print("\nchange                          runs  wall  agents  check replay(min)    cost  criteria replayed/judged   failures found by         goal moved   landed")
    for slug, c in rep["changes"].items():
        print(f"{slug[:30]:30}  {c['runs']:4} {c['wall_minutes']:5.1f} {c['agent_minutes']:7.1f} {c['machine_minutes']['check']:6.1f} {c['machine_minutes']['replay']:6.1f}      {k(c['cost']):>7}"
              f"  {c['replayed']:8}/{c['judged']:<6}          {', '.join(f'{a} {n}' for a, n in c['failures_found_by'].items()) or 'none':24}  {', '.join(f'{a} {n}' for a, n in c['goal_moved'].items()) or '-':11}  {'yes' if c['landed'] else 'no'}")
    print("\nprose                                         words  runs that read it")
    for f, p in rep["prose"].items():
        print(f"{f:44} {p['words']:6}  {p['runs_read']}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--last", type=int, default=30)
    p.add_argument("--since")
    p.add_argument("--json", action="store_true")
    a = p.parse_args()
    db = store.connect()
    rows = db.execute("SELECT * FROM run WHERE started_at >= ? ORDER BY id", (a.since,)).fetchall() if a.since else db.execute("SELECT * FROM (SELECT * FROM run ORDER BY id DESC LIMIT ?) ORDER BY id", (a.last,)).fetchall()
    rep = report(rows)
    print(json.dumps(rep, indent=1)) if a.json else show(rep)


if __name__ == "__main__":
    main()
