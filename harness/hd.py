#!/usr/bin/env python3
"""hd: every change's next step, from the change folders, git and the store (docs/ARCHITECTURE.md). Printing it changes
nothing. The other commands write one record each, for the actor named.

  hd [--follow]                         the list; --follow prints it, then each line that is new
  hd show <slug> [code|judge|plan]      a run's brief; the first call with a mode starts the run (the hook)
  hd new <slug> --track --title [--priority --deps --feature --goal --body --blocks <the change that waits for it>]
         [--unit <id>]... [the flags of hd criteria]   a unit whose scenarios a program writes files it with its criteria
  hd criteria <slug> [--unit <id>]... [--section <heading>]... [--npc <npc>] [--at x,y,plane] [--paths <glob>...]
                                        dev, before any code: freeze criteria.json, with the scenarios its units produce
  hd define <track> [--unit <id> --kind --source [--symbol]... [--of <unit>]]   revise the definition of done: from the sources, or one unit
  hd measure <track> [--limit n]        file every unit live's code handles and a program writes whole: the premise measures them
  hd unit <slug> <unit>... [--off]      name the units a filed change makes true, or take off what it does not
  hd progress [track] [--gaps | --todo [gap]]   how much of the definition is true, what is left and what stands before it
  hd ready <slug> [--next <what>]       dev: the branch's tip is done; for a finding, what refuses the same one next time
  hd verdict <slug> <rows.json>         qa: [{id, ok, note}] for every judged criterion
  hd ask <slug> <text> --option id:text[:effect] ... [--recommend id]      hd answer <slug> <option> [words]
  hd hold <slug|feature> [why] [--lift]        hd stop <slug>        hd restart
  hd replaced <feature> [<feature>...]  its PR is closed by a card, once the first of them has its own open; none named: no longer
  hd triage <comment id> finding|ask|ack [slug]
  hd approve <feature> <head>           hd close <slug|feature> <why>      the user's own
  hd publish <feature>                  carry out the approved card, from its first step not done: exit 0 published ·
                                        1 CI failed or a write was refused · 75 GitHub did not answer: run it again
"""
import argparse
import collections
import json
import os
import re
import signal
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import yaml  # noqa: E402

import facts  # noqa: E402
import ids  # noqa: E402
import publish  # noqa: E402
import room  # noqa: E402
import store  # noqa: E402
import upstream  # noqa: E402

LAND = f"python3 {store.ROOT}/harness/land.py"


def load():
    cfg = facts.config()
    all = facts.changes(cfg)
    return cfg, all, {**all, **facts.packages(cfg, all)}


def feature_lines(cfg, every, db, steps: dict) -> list:
    """The untriaged comments on each feature's PRs, whatever its packages wait for, then its card or publish once all have passed."""
    out, features, silent = [], {}, []
    for c, s in steps.values():
        if c.members:
            features.setdefault(c.feature, []).append((c, s))
    for feature, ps in features.items():
        prs = {c.slug: facts.pull(c) for c, _ in ps}
        if None in prs.values():
            silent.append(feature)
            continue
        ps = [(c, s) for c, s in ps if publish.takes(c, prs[c.slug])]
        for c, _ in ps:
            for x in publish.comments(c.repo.upstream, prs[c.slug]["number"]) if prs[c.slug] and not c.repo.releases else ():
                if x["user"]["login"] not in (publish.OWNER, *cfg.bots) and not db.execute("SELECT 1 FROM finding WHERE comment_id=?", (x["id"],)).fetchone():
                    out.append(f"triage   {x['id']} #{prs[c.slug]['number']} {x['user']['login']}: {x['body'][:160]!r}")
        if not ps or any(s.kind != "card" for _, s in features[feature]):
            continue
        head = publish.card_head([publish.package(c, prs[c.slug]) for c, _ in ps])
        c = db.execute("SELECT card.*, a.at AS approved, a.spent_at, a.spent_why FROM card LEFT JOIN approval a ON a.card=card.id WHERE feature=? AND head=? ORDER BY id DESC LIMIT 1", (feature, head)).fetchone()
        if all(p.replaced and prs[p.slug]["state"] != "open" for p, _ in ps) and not (c and c["approved"] and not c["spent_at"]):
            continue   # closed, and no publish of ours stopped at it
        needs = {p.slug: facts.depends(cfg, every, p) for p, _ in ps}
        said = json.loads(c["texts_json"]) if c else {}
        if not c or (c["spent_at"] and (c["spent_why"] != "published" or any(said.get(slug, {}).get("needs") and not on for slug, on in needs.items()))):   # or its body names PRs that are merged now
            out.append(f"card     {feature} @{head[:7]} is ready to draw: hd card {feature}")
        elif not c["approved"]:
            out.append(f"card     {feature} @{head[:7]} waits for the user: hd card {feature}")
        elif not c["spent_at"]:
            out.append(f"publish  {feature} @{head[:7]} approved, steps left: hd publish {feature}")
        else:
            out += [f"wait     {slug}  #{prs[slug]['number']} waits for the merge of {on}" for slug, on in needs.items() if on]
    if silent:
        out.append(f"wait     GitHub did not answer: no comment and no card is read of {', '.join(silent)}")
    return out


@facts.one_read()
def lines(cfg=None) -> list:
    cfg, all, both = load()
    db = store.connect()
    live = {r["change"]: r for r in store.live_runs(db)}
    count = {r[0]: r[1] for r in db.execute("SELECT change, count(*) FROM run GROUP BY change")}
    steps = {c.slug: (c, facts.next_step(cfg, all, c)) for c in both.values()}
    slots, runs, rest, together, due, asked = cfg.agents - len(live), [], [], {}, [], {}
    for tier, c in facts.order(both):
        s = steps[c.slug][1]
        at = f"{c.slug}  {c.repo.key} {tier}  runs {count.get(c.slug, 0)}"
        if (q := facts.question(c)) and (c.slug in live or c.repo.drives):   # whatever its step is, a landed change's too
            rest.append(f"wait     {at}  ask: {q}" + ("   (its run waits for the answer)" if c.slug in live else "   (the change is done: who asked waits for the answer)" if s.kind == "done" else ""))
            continue
        if c.slug in live or s.kind in ("done", "card") or tier > cfg.hold or not c.repo.drives:
            continue
        if s.kind == "run":
            due.append((("judge", "code").index(s.mode) if s.mode in ("judge", "code") else 2, len(due), f'run      Agent({s.role}, "hd show {c.slug} {s.mode}")   {at}  {s.why}'))
        elif s.kind == "premise":
            asked.setdefault(c.repo.key, []).append(c.slug)
        elif s.kind == "check":
            rest.append(f"check    {LAND} {c.slug} --check   {at}  {s.why}")
        elif s.kind == "land":
            together.setdefault(c.repo.key, []).append((c.slug, at, s.why))
        else:
            rest.append(f"wait     {at}  {s.why}")
    runs += [line for _, _, line in sorted(due)[:max(slots, 0)]]   # what is nearest to landing first: a judge, then code
    for slugs in asked.values():   # the unbuilt changes of one repo are played on live together, on one server
        rest.append(f"premise  {LAND} {' '.join(slugs)} --premise   live already holds their units: their scenarios are played there before any code")
    for ls in together.values():   # the passed changes of one repo land on one check and one replay
        rest.append(f"land     {LAND} {' '.join(s for s, _, _ in ls)}   " + ("" if len(ls) > 1 else f"{ls[0][1]}  ") + ls[0][2])
    for repo in cfg.repos.values():
        if not repo.drives:
            continue
        here = facts.live_commit(repo)
        for ref in [f"refs/remotes/{repo.remote}/{p}" for p in repo.pins] + ([repo.base] if repo.base != repo.live_ref else []):
            if facts.git(repo.path, "rev-parse", "-q", "--verify", ref, ok=(0, 1)) and not facts.is_ancestor(repo, ref, here):
                rest.append(f"land     {LAND} --from {ref} --repo {repo.key}   not on {repo.live} yet")
        if repo.running and (now := facts.running(repo)) != here:
            rest.append(f"deploy   {LAND} --deploy {repo.key}   runs {now[:9] + now[40:] or 'nothing'}, live is {here[:9]}")
        if repo.news and (why := facts.news(repo)):
            rest.append(f"news     {repo.news}   {why}")
    if why := room.low(cfg):
        rest.append(f"disk     {why}" + (f". On it: {there}; compaction is due" if (there := room.held(cfg)) else ""))
    for slug, r in live.items():
        runs.append(f"live     {slug}  {r['role']} {r['mode']}  runs {count[slug]}  agent {r['agent_id']}  {r['transcript']}")
    return runs + rest + feature_lines(cfg, all, db, steps)


def fetched() -> list:
    """The driven repos asked, then the list."""
    cfg, faults = facts.config(), []
    for repo in cfg.repos.values():
        if repo.drives:
            try:
                facts.fetch(repo)
                if repo.base != repo.live_ref:
                    facts.git(repo.path, "fetch", "-q", repo.base.split("/")[2])
            except facts.GitError as e:
                faults.append(f"fault    {e}")
    return faults + lines()


def followed(seen: set) -> set:
    """One pass: the lines that are new, printed. All of it is asked of a new `hd`: the harness's code and hd.yaml as they are
    now decide, and a pass that meets them half changed by a deploy is a fault line, not the end."""
    r = subprocess.run([sys.executable, os.path.abspath(__file__), "--fetch"], capture_output=True, text=True)
    now = r.stdout.splitlines() if not r.returncode else [*seen, f"fault    hd: {(r.stderr.strip().splitlines() or ['no answer'])[-1]}"]
    for line in now:
        if line not in seen:
            print(line, flush=True)
    return set(now)


def follow() -> None:
    """The list, then every line that is new. What cannot call us is asked once a minute: git, GitHub, and the kernel's count
    of the last minute's stall. What outlived its owner while no one looked goes at the start."""
    store.sweep()
    seen = set()
    while True:
        seen = followed(seen)
        if room.stalled():
            subprocess.run([sys.executable, os.path.join(store.ROOT, "stack", "sweep.py"), "stalled"])   # its lines are news too
        time.sleep(60)


def get(slug: str):
    cfg, all, both = load()
    if slug not in both:
        raise SystemExit(f"hd: no change {slug}")
    return cfg, all, both[slug]


@facts.one_read()
def show(a) -> None:
    cfg, all, c = get(a.slug)
    on = facts.beneath(cfg, all, c)
    opened = [at for p, at in on if at == facts.tip(p)]   # what is merged comes with upstream main
    first, *then = facts.git(c.repo.path, "merge-base", "--independent", *opened, *([c.repo.base] if len(opened) < len(on) else [])).split() if opened else [facts.start(c)]
    print(f"# {c.slug}: {c.title}\nrepo {c.repo.key} at {c.repo.path}   branch {c.branch} (from {first}{''.join(f', then git merge {x}' for x in then)})   folder {c.dir}")
    if c.members:
        print("members, in order: " + ", ".join(c.members))
    if on:
        print("builds on: " + ", ".join(f"{p.feature} at {at}" for p, at in on))
    if needs := facts.depends(cfg, all, c):
        print(f"depends on: {needs}. Its publish opens its body with that and the link to its own changes")
    if r := next((r for r in store.live_runs(store.connect()) if a.mode and r["change"] == c.slug), None):
        print(f"scratch files, in place of the session's scratchpad: {store.scratch(r)} (this run's alone, removed when it ends: what a successor needs goes in the change's folder, what a later change needs, a script or a recorded reply, in {os.path.join(store.ROOT, 'evidence', c.slug)})")
    s = facts.next_step(cfg, all, c)
    print(f"next: {s.kind} {s.role} {s.mode} {s.why}\n")
    print(c.read("change.md"))
    kind = lambda x: "replayed" if x.get("steps") else "paths: " + " ".join(x["paths"]) if x.get("paths") else f"no scenario of {x['without']}" if x.get("without") else f"judged, since {x.get('judged', 'no reason was given')}"
    print("## criteria" + ("" if c.members or facts.agreed(c) else " (none agreed yet: yours to write first)") + "\n" + "\n".join(f"- {x['id']} ({kind(x)}): {x['text']}   [{x['source']}]" for x in c.criteria))
    if c.members and not c.repo.releases and (head := facts.tip(c)):   # what the PR's box on the build and the boot is ticked from
        print(f"\n## its head alone on upstream main and what it builds on, nothing of live in it\n{head}: " + (f"PASSED ({c.repo.alone or c.repo.check})" if facts.stood(c) else f"not passed; {LAND} {c.slug} --check runs it"))
    if c.members and c.repo.releases and (head := facts.tip(c)):
        last, since = facts.last_release(cfg, all, c, head)
        print(f"\n## its files\nmade of {head}: " + ("built and played, in " + facts.assets(c) if facts.stood(c) else f"not built and played; {LAND} {c.slug} --check does both")
              + f"\nchanged since the release before it, {last or 'none'}: git -C {c.repo.path} log --first-parent {head}" + (f" ^{since}" if since else ""))
    if v := (facts.verdicts(c) or [None])[-1]:
        print(f"\n## last verdict, at {v.commit[:7]}: {'PASS' if v.data['ok'] else 'FAIL'}\n" + "\n".join(f"- {x['id']}: {x['note']}" for x in v.data["rows"] if not x["ok"]))
    if not c.members and (edits := facts.git(c.repo.path, "rev-parse", "-q", "--verify", f"refs/land/{c.slug}", ok=(0, 1))):
        print(f"\n## committed on its merge with live, and not on its branch\ngit -C {c.repo.path} diff {edits[:9]}^ {edits[:9]}")
    for x in c.asks:
        print(f"\n## asked: {x['text']}\nanswer: {x.get('answer', 'none yet')} {x.get('words', '')}")
    past = store.connect().execute("SELECT * FROM run WHERE change=? AND ended_at IS NOT NULL ORDER BY id", (c.slug,)).fetchall()
    if past:
        print("\n## earlier runs\n" + "\n".join(f"- {r['role']} {r['mode']}: {r['record'] or r['end_kind']}   {r['transcript']}" for r in past))
    if a.mode == "judge" and not c.members and (tree := checked(c)):   # what the programs already decided, so the judge runs none of them
        print(f"\n## checked\ntree {tree['tree']}: " + ", ".join(f"{k} {v}" for k, v in tree["steps"].items()) + f"; its logs are in {c.repo.path}/.worktrees/check-{c.slug}/build/check/. "
              "Run no check and no replay: the landing does both again on the tree it lands.")
    for f in (os.path.join("tracks", {"server": "fork"}.get(c.repo.key, c.repo.key), "track.md"), *([os.path.join("harness", "brief", a.mode + ".md")] if a.mode else ())):
        if os.path.exists(os.path.join(store.ROOT, f)):   # the track's rules, then the run's own procedure: read once, here
            print(f"\n## {'your run' if 'brief' in f else 'the rules of the track'} ({f})\n" + open(os.path.join(store.ROOT, f)).read())


def checked(c) -> dict:
    """The last tree `land.py --check` made of the change, with how its check and its replay ended: read from the steps' log."""
    out = {}
    try:
        for s in map(json.loads, open(os.path.join(store.STATE, "steps.jsonl"))):
            if s["name"] == f"check-{c.slug}" and s["repo"] == c.repo.key:
                out = {"tree": s["tree"], "steps": {**(out["steps"] if out.get("tree") == s["tree"] else {}), s["step"]: "passed" if s["result"] == "cached" else s["result"]}}
    except OSError:
        pass
    return out


def write(path: str, text: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".new", "w") as f:
        f.write(text)
    os.replace(path + ".new", path)


def edit(c, **fields) -> None:
    """Set or clear (None) front matter of change.md, the body untouched."""
    front, body = re.match(r"---\n(.*?)\n---\n(.*)", c.read("change.md"), re.S).groups()
    f = yaml.safe_load(front) or {}
    f.update(fields)
    write(os.path.join(c.dir, "change.md"), "---\n" + yaml.safe_dump({k: v for k, v in f.items() if v is not None}, sort_keys=False) + "---\n" + body)


def define(a) -> None:
    """Revise a product's definition of done. With no --unit, from what its sources show now (the repo's `define` command);
    with one, a unit an analysis found. The sources' units are what the sources show now; one an analysis added, or a change
    names, is never dropped: what was true of the game stays wanted."""
    cfg = facts.config()
    repo = cfg.repos[a.track]
    if a.unit:
        if not (a.kind and a.source):
            raise SystemExit("hd define: a unit has a --kind and a --source: where the official game shows it")
        rows = [{"id": a.unit, "kind": a.kind, "source": a.source, "symbols": a.symbol, "by": "analysis", **({"of": a.of} if a.of else {})}]
    else:
        if not repo.define:
            raise SystemExit(f"hd define: hd.yaml gives {repo.key} no `define`")
        r = subprocess.run(repo.define, shell=True, cwd=repo.path, text=True, stdout=subprocess.PIPE, env={**os.environ, "HD_ROOT": store.ROOT, "HD_LIVE": facts.live_commit(repo), "HD_RECORDINGS": cfg.recordings})
        if r.returncode:
            raise SystemExit(f"hd define: {repo.key}'s define failed: nothing is revised")
        rows = [json.loads(l) for l in r.stdout.splitlines() if l.strip()]
    units = facts.definition(cfg, repo)
    if stray := [u["of"] for u in rows if u.get("of") and u["of"] not in units and u["of"] not in {x["id"] for x in rows}]:
        raise SystemExit(f"hd define: no unit {stray[0]} to be a part of")
    new, revised = [u for u in rows if u["id"] not in units], [u for u in rows if u["id"] in units and units[u["id"]] != u]
    named = {u for c in facts.changes(cfg).values() for u in c.units}
    gone = [] if a.unit else [k for k, u in units.items() if k not in {x["id"] for x in rows} and u.get("by") != "analysis" and k not in named and k not in {x.get("of") for x in units.values()}]
    for k in gone:
        del units[k]
    units.update({u["id"]: u for u in rows})
    folder = os.path.join(cfg.changes, "definition")
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, repo.key + ".json"), "w") as f:
        f.write("[\n" + ",\n".join(json.dumps(units[k], ensure_ascii=False, sort_keys=True) for k in sorted(units)) + "\n]\n")
    facts.save(folder, f"definition: {repo.key} +{len(new)} ~{len(revised)} -{len(gone)}")
    print(f"{repo.key}: {len(units)} units, {len(new)} new, {len(revised)} revised" + (f", {len(gone)} no longer shown by the sources" if gone else ""))
    left = collections.Counter()
    for u in units.values():
        left.update(u.get("open", {}))
    if ways := sum(u.get("ways", 0) for u in units.values()):   # what the generator leaves: its largest kind is the next rule to write
        whole = sum(1 for u in units.values() if u.get("ways") and not u.get("open"))
        print(f"{repo.key}: {ways - sum(left.values())} of {ways} generated scenarios are whole, {whole} units wholly; a run completes: " + (", ".join(f"{k} {n}" for k, n in left.most_common()) or "none"))


def progress(a) -> None:
    """How much of each product's definition of done is true of what runs, by kind; --todo lists the units that are not, those whose scenarios are generated whole first."""
    cfg = facts.config()
    all = facts.changes(cfg)
    for repo in cfg.repos.values():
        rows = facts.progress(cfg, all, repo) if a.track in ("", repo.key) else []
        if not rows:
            continue
        filed = {u for c in all.values() if not c.closed for u in c.units}
        if a.gaps:   # what stands between each undone unit and done, counted: where planning looks first
            live, n = facts.live_commit(repo), collections.Counter()
            for u, done in rows:
                if not done:
                    n[facts.gap(repo, u, live, filed)] += 1
            print(f"{repo.key}  {sum(done for _, done in rows)} of {len(rows)} done")
            print("\n".join(f"  {n[k]:>5}  {k:<9} {why}" for k, why in facts.GAPS if n[k]))
            print(f"  `hd progress {repo.key} --todo <gap>` lists them")
            continue
        if a.todo:
            live = facts.live_commit(repo)
            rows = [(u, done) for u, done in rows if done or a.todo is True or facts.gap(repo, u, live, filed) == a.todo]
            left = lambda u: sum(u.get("open", {}).values()) if u.get("ways") else float("inf")   # those a run adds no scenario step to come first
            print("\n".join(f"{u['id']}  {u['source']}" + ("" if not u.get("ways") else f"  {u['ways']} scenarios, " + (", ".join(f"{k} {n}" for k, n in u["open"].items()) + " for a run" if u.get("open") else "whole"))
                            for u, done in sorted(rows, key=lambda r: left(r[0])) if not done))
            continue
        kinds = {}
        for u, done in rows:
            k = kinds.setdefault(u["kind"], [0, 0])
            k[0] += done
            k[1] += 1
        done, total = sum(k[0] for k in kinds.values()), len(rows)
        print(f"{repo.key}  {done}/{total}  {100 * done / total:.2f}%   " + "  ".join(f"{k} {v[0]}/{v[1]}" for k, v in sorted(kinds.items())))


def new(a) -> None:
    cfg, all, both = load()
    if a.slug in all or not re.fullmatch(r"[a-z0-9][a-z0-9.-]*", a.slug):
        raise SystemExit(f"hd new: {a.slug} exists or is no slug")
    if a.blocks and a.blocks not in both:
        raise SystemExit(f"hd new: --blocks names no change: {a.blocks}")
    package = both[a.blocks] if a.blocks and both[a.blocks].members else None
    if package:   # it waits for its members, so what it lacks is one
        if a.track != package.repo.key or a.feature not in ("", package.feature):
            raise SystemExit(f"hd new: what {a.blocks} lacks is a member of it: --track {package.repo.key}, feature {package.feature}. What that member needs elsewhere --blocks the member")
        a.feature = package.feature
    f = {"track": a.track, "priority": a.priority, "deps": a.deps, "feature": a.feature, "goal": a.goal, "units": a.unit}
    repo = cfg.repos.get(a.track)
    for u in a.unit if repo else ():   # a unit of the definition of done, never a guess
        if u not in facts.definition(cfg, repo):
            raise SystemExit(f"hd new: {repo.key}'s definition has no unit {u}: `hd progress {repo.key} --todo` lists them, `hd define` adds what an analysis found")
    written = bool(repo) and any(facts.definition(cfg, repo)[u]["kind"] in WRITTEN for u in a.unit)   # a program writes what done means from the unit's source
    if lost := [u for u in a.unit if written and facts.definition(cfg, repo)[u]["kind"] in WRITTEN and not (a.at or facts.place(repo, facts.live_commit(repo), facts.definition(cfg, repo)[u]))]:
        raise SystemExit(f"hd new: no recording and no spawn of live shows where {lost[0].split(':', 1)[1]} stands: --at x,y,plane")   # before anything is filed
    if written:
        f["hold"] = "being filed: its unit's criteria are not written yet"   # the list offers no run on a change half filed
    d = os.path.join(cfg.changes, a.slug)
    write(os.path.join(d, "change.md"), "---\n" + yaml.safe_dump({k: v for k, v in f.items() if v}, sort_keys=False) + f"---\n# {a.title}\n\n{a.body}\n")
    try:
        facts.parse(d, cfg)
    except SystemExit:
        os.remove(os.path.join(d, "change.md"))
        os.rmdir(d)
        raise
    facts.save(d, f"{a.slug}: filed")
    if a.blocks and not package:   # the change that met the blocker waits for it
        edit(all[a.blocks], deps=[*all[a.blocks].deps, a.slug])
        facts.save(all[a.blocks].dir, f"{a.blocks}: waits for {a.slug}")
    print(f"filed {a.slug}" + (f": {a.blocks} waits for it, hand back `{a.blocks}: filed {a.slug}`" if a.blocks else ": nothing waits for it, go on with your own change"))
    if written:
        criteria(a)
        c = load()[1][a.slug]
        edit(c, hold=None)
        facts.save(c.dir, f"{a.slug}: filed with its criteria")


WRITTEN = {"dialogue", "shop"}   # the kinds of unit whose scenarios a program writes from the source


def measure(a) -> None:
    """File a change for each undone unit that live's code already names and whose scenarios a program writes whole (the gap
    `measure`): the premise then plays them on live, on one server. What passes is closed and counted, with no run; what is
    refused is a change with its criteria frozen and its failing step known."""
    cfg, all, _ = load()
    repo = cfg.repos[a.track]
    live, named = facts.live_commit(repo), {u for c in all.values() for u in c.units}
    todo = [u for u, done in facts.progress(cfg, all, repo) if not done and facts.gap(repo, u, live, named) == "measure"]
    for u in todo[:a.limit or None]:
        name = u["id"].split(":", 1)[1]
        slug = re.sub(r"[^a-z0-9]+", "-", f"{u['kind']} {name}".lower()).strip("-")[:60]
        try:
            new(argparse.Namespace(slug=slug, track=a.track, title=f"{name}: {u['kind']} as the official game has it", priority=a.priority, deps=[], feature="", goal="", blocks="",
                                   body=f"Filed by `hd measure`: live's code already names {', '.join(u['symbols'])}. Source: {u['source']}.", unit=[u["id"]],
                                   section=None, npc=None, at=None, paths=[], wikitext=a.wikitext, shoptext=None))
        except SystemExit as e:   # one unit's source failing it does not stop the others
            print(f"not filed {u['id']}: {e}")
    print(f"{min(len(todo), a.limit or len(todo))} of {len(todo)} measurable units filed: the list's `premise` line plays them on live")


def unit(a) -> None:
    """Name the units of the definition a change makes true: for one filed before its units were defined. --off takes off
    those it does not: a landed change's are counted done."""
    cfg, _, c = get(a.slug)
    if a.off:
        if stray := [u for u in a.unit if u not in c.units]:
            raise SystemExit(f"hd unit: {c.slug} does not name {stray[0]}; it names: {', '.join(c.units) or 'none'}")
        edit(c, units=[u for u in c.units if u not in a.unit] or None)
        return facts.save(c.dir, f"{c.slug}: does not make {', '.join(a.unit)}")
    if stray := [u for u in a.unit if u not in facts.definition(cfg, c.repo)]:
        raise SystemExit(f"hd unit: {c.repo.key}'s definition has no unit {stray[0]}")
    edit(c, units=sorted({*c.units, *a.unit}))
    facts.save(c.dir, f"{c.slug}: makes {', '.join(a.unit)}")


def generated(units: list, a, all: dict, also: list, repo) -> list:
    """What a program writes from a unit's source: a dialogue's scenarios from its transcript, a shop's stock from its page.
    Each starts at --at, or on the tile a recording shows its target standing on."""
    sys.path.insert(0, os.path.join(store.ROOT, "stack"))
    import dialogue
    import shop
    out, shops = [], {k.split(":", 1)[1]: x.get("npc", "") for k, x in all.items() if x["kind"] == "shop"}
    for u in units:
        name = u["id"].split(":", 1)[1]
        if u["kind"] == "dialogue":
            text, day = (open(a.wikitext).read(), "file") if a.wikitext else dialogue.fetch(name)
            rows = dialogue.criteria(name, text, day, only=a.section or (), starts=u.get("starts"))
            for i, row in enumerate(rows):   # a way that ends by opening the NPC's own shop reads it: the shop's unit is made true with it
                page, own = dialogue.run_by(name, (re.fullmatch(r"opens=(.+)", row.get("then", "")) or ["", ""])[1].strip(), shops)
                if own:
                    rows[i] = shop.after(row, page, *((open(a.shoptext).read(), "file") if a.shoptext else shop.fetch(page)))
                    also.append("shop:" + page)
                elif page:
                    row["text"] += f"; the wiki's {page} names {shops[page] or 'no one'} as its owner, not {name}: find which shop opens"
        elif u["kind"] == "shop":
            if not (a.npc or u.get("npc")):
                raise SystemExit(f"hd criteria: the wiki names no owner of {name}: --npc, who is traded with")
            text, day = (open(a.wikitext).read(), "file") if a.wikitext else shop.fetch(name)
            rows = shop.criteria(name, a.npc or u["npc"], text, day)
        else:
            continue
        there = [int(n) for n in a.at.split(",")] if a.at else facts.place(repo, facts.live_commit(repo), u)
        if not there:   # a scenario that starts nowhere is refused for where it stands, which says nothing of what is built
            raise SystemExit(f"hd criteria: no recording and no spawn of live shows where {name} stands: --at x,y,plane")
        x, y, plane = there
        there = [{"tool": "type_chat", "arguments": {"text": f"::tele {x} {y} {plane}"}}, {"tool": "wait_for", "arguments": {"condition": "at_tile", "x": x, "y": y, "range": 1, "timeoutMs": 20000}},
                 {"tool": "wait_for", "arguments": {"condition": "ticks", "value": 3}}]
        out += [{**c, "steps": there + c["steps"], **({"recorded": u["recorded"]} if u.get("recorded") else {})} for c in rows]   # what the official game is recorded doing here
    return [{**c, "generated": True} for c in out]   # a program wrote what it expects: a pass on live needs no one's word


def shaped(c, rows: list) -> None:
    """A row's quest mode and the case it says does not apply are ones the server's scenarios have."""
    for key, known in ("quests", upstream.MODES), ("without", tuple(upstream.CASES)):
        if bad := [x["id"] for x in rows if key in x and (x[key] not in known or not c.repo.gamevals)]:
            raise SystemExit(f"hd: {bad[0]}: `{key}` is of a server change, one of {', '.join(known)}")
    if both := [x["id"] for x in rows if x.get("without") and (x.get("steps") or x.get("paths"))]:
        raise SystemExit(f"hd: {both[0]}: `without` says in its text why a case does not apply, with no steps and no paths")


def criteria(a) -> None:
    """Freeze what done means, before any code: criteria.json as its author wrote it, with what the generators add. Asked again
    while there is still no code of its own, it freezes the list as it then is; from the first such commit a criterion changes only by an answer."""
    cfg, all, c = get(a.slug)
    if c.members:
        raise SystemExit(f"hd criteria: {c.slug} is a package: its criteria are standing")
    units = facts.definition(cfg, c.repo)
    if stray := [u for u in a.unit if u not in units]:
        raise SystemExit(f"hd criteria: {c.repo.key}'s definition has no unit {stray[0]}: `hd progress {c.repo.key} --todo` lists them, `hd define` adds what an analysis found")
    was, by_answer = facts.agreed(c), "one changes only by an answer (hd ask with an option whose effect is add <id>, waive <id> or correct)"
    if facts.landing(cfg, c):
        raise SystemExit(f"hd criteria: {c.slug} is live: new scope is a new change")
    if code := facts.own_code(all, c):
        raise SystemExit("\n  ".join([f"hd criteria: {c.branch} already holds code: " + (by_answer if was else "what done means is written from the sources before it")
                                      + ". It counts the commits below, which neither live nor a dep holds, one it was reset from too. Another open change's: name that change in `deps` of change.md. "
                                      "Its own: undo nothing to get past this, hd ask", *code[:10], *([f"and {len(code) - 10} more"] if code[10:] else [])]))
    rows, decided = c.criteria, facts.decided(c)
    made, also = sorted({*c.units, *a.unit}), []
    rows += [x for x in generated([units[u] for u in made if u in units], a, units, also, c.repo) if x["id"] not in {*decided, *(y["id"] for y in rows)}]
    made = sorted({*made, *also})
    if a.paths and not any(x.get("paths") for x in rows):
        scope, live = {"id": "scope", "text": "the change touches these paths alone", "source": "the definition", "paths": list(a.paths)}, facts.live_commit(c.repo)
        for u in (units[u] for u in made if u in units and units[u]["kind"] in WRITTEN and c.repo.spawns):   # an NPC live places nowhere is placed by the change
            if u["symbols"] and subprocess.run(["git", "-C", c.repo.path, "grep", "-q", "-w", "-F", *(x for s in u["symbols"] for x in ("-e", s)), live, "--", c.repo.spawns]).returncode:
                scope["paths"].append(c.repo.spawns + "/*")
                scope["text"] += f", and {c.repo.spawns}: live places none of {', '.join(u['symbols'])}"
        rows.append(scope)
    ids = [x.get("id") for x in rows]
    if not rows or len(set(ids)) != len(ids) or any(not x.get(k) for x in rows for k in ("id", "text", "source")):
        raise SystemExit("hd criteria: criteria.json is a list of {id, text, source, on?, quests?, steps? | paths? | without? | judged?}, each id once, and not empty")
    shaped(c, rows)
    if bare := [x["id"] for x in rows if not any(x.get(k) for k in ("steps", "paths", "without", "judged"))]:
        raise SystemExit(f"hd criteria: {', '.join(bare)}: a criterion carries `steps` a client replays or `paths` the landing holds; one that only a reader can judge "
                         "says why no program can show it, in `judged`, and costs the change a second run")
    if was and (undone := facts.moved(was, rows, decided)):
        raise SystemExit(f"hd criteria: {undone} is as an answer left it (git log -- {c.dir}/criteria.json): {by_answer}")
    write(os.path.join(c.dir, "criteria.json"), json.dumps(rows, indent=1) + "\n")
    if made != sorted(c.units):
        edit(c, units=made)
    r = subprocess.run([sys.executable, os.path.join(store.ROOT, "stack", "verify.py"), "--read", c.slug], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"hd criteria: not frozen, the steps' form is refused:\n{r.stdout.strip()}")
    if adds := [l.removeprefix("adds ") for l in r.stdout.splitlines() if l.startswith("adds ")]:
        print("\n".join(["not in the client yet: the change adds each, or it is misspelt and `land.py --check` refuses it:", *(f"  {l}" for l in adds)]))
    facts.save(c.dir, f"{c.slug}: criteria", always=True)   # the freeze, where another command already committed the file
    n = lambda k: sum(1 for x in rows if x.get(k))
    print(f"{c.slug}: criteria ({n('steps')} replayed, {n('paths')} of paths, {n('judged')} judged)")
    c = get(a.slug)[2]
    if facts.added(cfg, c):
        print(f"then: {LAND} {c.slug} --premise   (live already holds {', '.join(c.units)}: if the scenarios pass there, there is nothing to build)")


def goal_stands(c) -> None:
    if moved := facts.moved_goal(c):
        raise SystemExit(f"hd: criterion {moved} no longer asks what was written before the code: a dev corrects only the steps without `expect`, "
                         f"a judge nothing. Put it back (git log -- {c.dir}/criteria.json); a wrong one is hd ask, a missing one hd ask with an `add <id>` option")


def ready(a) -> None:
    cfg, all, c = get(a.slug)
    if not c.members and not facts.agreed(c):
        raise SystemExit(f"hd ready: {c.slug} has no agreed criteria: hd criteria {c.slug} comes before the code")
    if not facts.tip(c):
        raise SystemExit(f"hd ready: no branch {c.branch}")
    if left := facts.lacks(cfg, all, c):
        raise SystemExit(f"hd ready: {c.branch} lacks {left}: git cherry-pick each onto it, an adapted pick with its author date and subject kept; what it builds on comes by git merge")
    if again := facts.amended(cfg, all, c):
        raise SystemExit(f"hd ready: {c.branch}: its package's head has a pick under the author, author date and subject of {again}, and not this patch: date each anew (git commit --amend --no-edit --date=now), and the package picks it once it landed")
    goal_stands(c)
    if a.next:
        kind, _, what = a.next.partition(": ")
        if kind not in ("rule", "scenario", "question", "none") or not what.strip() or kind == "scenario" and not any(x["id"] == what and x.get("steps") for x in c.criteria):
            raise SystemExit("hd ready: --next is `rule: <the check's rule, or the harness change filed for it>`, `scenario: <the id of a replayed criterion of this change>`, `question: <a judge's>` or `none: <why>`")
    elif not c.refused_by and store.connect().execute("SELECT 1 FROM finding WHERE change=?", (c.slug,)).fetchone():
        raise SystemExit(f'hd ready: {c.slug} answers a finding: --next "rule|scenario|question|none: <what refuses the same finding next time, or why nothing can>"')
    for x in c.criteria:   # with no judge to read a scenario's route, a dev's step may not say what the scenario must show
        was = {y["id"]: y for y in facts.agreed(c)}.get(x["id"], {})
        if not facts.judged(c) and x.get("steps") and [s for s in x["steps"] if s not in was.get("steps", []) and not route(s)]:
            raise SystemExit(f"hd ready: {x['id']}: with nothing judged, a step added after the criteria were frozen only gets there ({', '.join(sorted(ROUTE))}, ::tele); another is hd ask with --propose")
    if c.repo.gamevals and not c.members and (left := {k: v for k, v in upstream.asked(c.repo, facts.tip(c), facts.told_from(c.repo, facts.tip(c), facts.live_commit(c.repo))).items() if k not in upstream.shown(c.criteria)}):
        raise SystemExit("\n".join([f"hd ready: {c.slug}: its scenarios do not show what its code asks of them:", *(f"  {case}: {at} {what} -> {upstream.CASES[case]}" for case, (at, what) in left.items()),
                                    f"One scenario may show several. A case that does not apply is a criterion {{id, text: why, source, without: <case>}}. Each comes by an answer: hd ask {c.slug} <text> --option add:<what>:correct --recommend add --propose <file of whole criteria>"]))
    if c.members and c.repo.gamevals:
        plan, unread = ids.settle(c.repo, c.slug, c.branch, [at for _, at in facts.beneath(cfg, all, c)])
        for (table, name), (old, new, why) in plan.items():
            print(f"{table}.{name}: {old} -> {new}   ({why})")
        if unread:
            print(f"not read for the numbers they give: {', '.join(unread)}")
    if c.members and c.repo.gamevals and upstream.unmarked(c.repo, facts.tip(c), facts.told_from(c.repo, facts.tip(c), *(at for _, at in facts.beneath(cfg, all, c))), c.read("pr-body.md")):
        raise SystemExit(f"hd ready: {c.slug}: pr-body.md lists guesses and no line of its own marks one: `// UNVERIFIED: <what> (<basis>)` in a member where the code makes each guess or uses its data, `#` in TOML, never in .data/raw-cache")
    if a.next:
        edit(c, refused_by=a.next)
        facts.save(c.dir, f"{c.slug}: what refuses its finding next time")
    print(f"{c.slug}: ready {facts.set_ready(c).commit}")


def verdict(a) -> None:
    _, _, c = get(a.slug)
    goal_stands(c)   # the judge judges what was written before the code: a gap it finds is hd ask with an add option
    rows, r = json.load(open(a.rows)), facts.ready(c)
    if not r or r.commit != facts.tip(c):
        raise SystemExit(f"hd verdict: {c.branch} has no ready mark at its tip")
    want, got = set(facts.judged(c)), {x["id"] for x in rows}
    if missing := want - got:
        raise SystemExit(f"hd verdict: not judged: {', '.join(sorted(missing))}")
    if stray := got - {x["id"] for x in c.criteria}:
        raise SystemExit(f"hd verdict: no such criterion: {', '.join(sorted(stray))}")
    if silent := [x["id"] for x in rows if not x.get("ok") and not x.get("note")]:
        raise SystemExit(f"hd verdict: a failure needs its note: {', '.join(silent)}")
    ok = all(x["ok"] is True for x in rows)
    facts.add_verdict(c, ok, [{"id": x["id"], "ok": x["ok"] is True, "note": x.get("note", "")} for x in rows], "qa")
    print(f"{c.slug}: {'PASS' if ok else 'FAIL'}")


ROUTE = {"walk_to", "wait_for", "find_path", "set_camera"}


def route(step: dict) -> bool:
    """A step that only gets the player there: it cannot say what the scenario must show."""
    return step["tool"] in ROUTE or (step["tool"] == "type_chat" and step.get("arguments", {}).get("text", "").startswith("::tele ") and "expect" not in step)
EFFECTS = ("dep", "waive", "add", "close", "accept-difference", "correct")
# The text keeps its colons: an effect is what follows the last one, a lowercase word right after the text (not `::tele`, `at: noon`, `Transcript:Hans`).
OPTION = re.compile(r"(?P<id>[^:]+):(?P<text>.+?)(?:(?<=[^\s:]):(?P<effect>[a-z][^:]*))?", re.S)


def void(all: dict, c, effect: str, propose: list) -> str:
    """Why `hd answer` could not carry out an option's effect on this change, or ''."""
    kind, _, what = effect.partition(" ")
    if kind == "dep" and (what not in all or what == c.slug):
        return "it names no other change (hd new files one)"
    if kind in ("waive", "accept-difference") and what not in {x["id"] for x in c.criteria}:
        return f"{c.slug} has no such criterion"
    if kind == "add" and not what:
        return "it names no id for the criterion"
    if kind == "correct" and not propose:
        return "--propose gives no criteria"
    return "a package ends with its feature: hd close <feature>, the user's" if kind == "close" and c.members else ""


def ask(a) -> None:
    _, all, c = get(a.slug)
    goal_stands(c)   # the user's answer is committed with the folder as it is
    propose = json.load(open(a.propose)) if a.propose else []
    shaped(c, propose)
    if stray := [x["id"] for x in propose if x["id"] not in {y["id"] for y in c.criteria} and not (x.get("without") or x.get("steps"))]:
        raise SystemExit(f"hd ask: --propose corrects a criterion that exists, or adds one with steps or `without`, not {', '.join(stray)}")
    if bad := [o for o in a.option if not OPTION.fullmatch(o)]:
        raise SystemExit(f"hd ask: an option is id:text[:effect], not {', '.join(bad)}")
    options = [{k: v for k, v in OPTION.fullmatch(o).groupdict().items() if v} for o in a.option]
    if bad := [o["effect"] for o in options if o.get("effect") and o["effect"].split()[0] not in EFFECTS]:
        raise SystemExit(f"hd ask: no such effect: {', '.join(bad)} (one of {', '.join(EFFECTS)}; a colon of the text there takes a space after it)")
    if bad := [f"{o['effect']}: {why}" for o in options if (why := void(all, c, o.get("effect", ""), propose))]:
        raise SystemExit(f"hd ask: no answer could carry out {'; '.join(bad)}")
    if a.recommend and a.recommend not in {o["id"] for o in options}:
        raise SystemExit(f"hd ask: --recommend names no option")
    write(os.path.join(c.dir, "ask.yaml"), yaml.safe_dump(c.asks + [{"text": a.text, "options": options, **({"recommend": a.recommend} if a.recommend else {}), **({"propose": propose} if propose else {})}], sort_keys=False))
    facts.save(c.dir, f"{c.slug}: ask")
    print(f"{c.slug}: ask\nthen: hd answered {c.slug}   (it ends when the question is answered; hand back `{c.slug}: ask` only when it says the user's)")


USERS = ("accept-difference", "close")


def answered(a) -> None:
    """Ends when the change's open question is answered, with the answer: the run that asked goes on. A question only the user settles ends it at once."""
    while True:
        cfg, all, c = get(a.slug)
        asks = c.asks
        q = next((x for x in asks if not x.get("answer")), None)
        if not q:
            last = asks[-1] if asks else {}
            print(f"{a.slug}: answered {last.get('answer', '')}" + (f": {last['words']}" if last.get("words") else ""))
            if asks and facts.effects(c)[-1][1] == "dep" and (why := facts.unmet(cfg, all, c)):
                print(f"{why}: {c.slug} waits for it, hand back `{c.slug}: filed {facts.effects(c)[-1][2]}`")
            return
        if any(o.get("effect", "").split()[:1] in ([u] for u in USERS) for o in q["options"]):
            print(f"{a.slug}: the user's to answer: hand back `{a.slug}: ask`")
            return
        time.sleep(5)


def answer(a) -> None:
    _, _, c = get(a.slug)
    asks = c.asks
    q = next((x for x in asks if not x.get("answer")), None)
    o = q and next((o for o in q["options"] if o["id"] == a.option), None)
    if not o:
        raise SystemExit(f"hd answer: {c.slug} has no open question with option {a.option}")
    kind, _, what = o.get("effect", "").partition(" ")
    if kind == "dep" and not c.members:   # a package has no change.md: the answer itself is what it waits by (facts.packages)
        edit(c, deps=[*c.deps, what])
    elif kind == "waive":
        write(os.path.join(c.dir, "criteria.json"), json.dumps([x for x in c.criteria if x["id"] != what], indent=1) + "\n")
    elif kind == "add" and what not in {x["id"] for x in c.criteria}:
        write(os.path.join(c.dir, "criteria.json"), json.dumps([*c.criteria, {"id": what, "text": a.words or o["text"], "source": "the answer on the change", "judged": "added by an answer, with no steps"}], indent=1) + "\n")
    elif kind == "accept-difference":
        write(os.path.join(c.dir, "criteria.json"), json.dumps([{**x, "text": a.words, "source": "user"} if x["id"] == what else x for x in c.criteria], indent=1) + "\n")
    elif kind == "correct":   # the asker's corrected criteria, agreed by this answer
        rows = {**{x["id"]: x for x in c.criteria}, **{x["id"]: x for x in q.get("propose", ())}}
        write(os.path.join(c.dir, "criteria.json"), json.dumps(list(rows.values()), indent=1) + "\n")
    elif kind == "close":
        edit(c, closed=a.words or o["text"])
    q.update(answer=a.option, words=a.words)
    write(os.path.join(c.dir, "ask.yaml"), yaml.safe_dump(asks, sort_keys=False))
    facts.save(c.dir, f"{c.slug}: answered {a.option}")


def hold(a) -> None:
    _, all, _ = load()
    cs = [all[a.what]] if a.what in all else [c for c in all.values() if c.feature == a.what]
    if not cs:
        raise SystemExit(f"hd: no change or feature {a.what}")
    for c in cs:
        edit(c, **({"closed": a.why} if a.cmd == "close" else {"hold": None if a.lift else a.why or "the user"}))
        facts.save(c.dir, f"{c.slug}: {'lifted' if a.cmd == 'hold' and a.lift else a.cmd}")
    if a.cmd == "close":
        store.sweep()


def replaced(a) -> None:
    """Mark every change of a feature as replaced by other features, or by none again. What was approved of it is void: it was
    for the PR as it stood."""
    cfg, all, _ = load()
    cs = [c for c in all.values() if c.feature == a.feature and not c.closed]
    if not cs or any(c.repo.releases or not c.repo.upstream for c in cs):
        raise SystemExit(f"hd replaced: {a.feature} is no open feature with a PR")
    for f in a.by:
        ps = facts.parts(cfg, all, f)
        if f == a.feature or not ps or any(p.replaced or p.repo.releases for p in ps):
            raise SystemExit(f"hd replaced: {f} is not another open feature that takes a PR of its own")
    for c in cs:
        edit(c, replaced=list(dict.fromkeys(a.by)) or None)
        facts.save(c.dir, f"{c.slug}: replaced by {', '.join(a.by) or 'none'}")
    store.connect().execute("UPDATE approval SET spent_at=?, spent_why='replaced' WHERE spent_at IS NULL AND card IN (SELECT id FROM card WHERE feature=?)", (store.now(), a.feature))


def stop(a) -> None:
    db = store.connect()
    r = db.execute("SELECT id FROM run WHERE change=? AND ended_at IS NULL", (a.slug,)).fetchone()
    if not r:
        raise SystemExit(f"hd stop: {a.slug} has no live run")
    store.end_run(db, r["id"], "stop")


def triage(a) -> None:
    cfg, all, both = load()
    for c in both.values():
        pr = publish.pr_of(c) if c.members and not c.repo.releases else None   # a release has no comments
        x = pr and next((x for x in publish.comments(c.repo.upstream, pr["number"]) if x["id"] == a.comment), None)
        if x:
            slug = a.slug or f"{c.repo.key}-{pr['number']}-c{a.comment}"
            if a.kind == "finding":
                new(argparse.Namespace(slug=slug, track=c.repo.key, title=f"Finding on #{pr['number']}", priority=c.priority, deps=[], feature=c.feature, goal="", blocks="", unit=[],
                                       body="\n".join("> " + line for line in x["body"].splitlines()) + f"\n\n{x['html_url']}"))
            store.connect().execute("INSERT OR REPLACE INTO finding(comment_id, repo, pr, triage, change) VALUES (?,?,?,?,?)", (a.comment, c.repo.upstream, pr["number"], a.kind, slug if a.kind == "finding" else None))
            return
    raise SystemExit(f"hd triage: no comment {a.comment} on an open package's PR")


def feature_of(name: str):
    """(config, the feature's packages a card has something to do for, their PRs), all of them passed at the head they have now."""
    cfg, every, both = load()
    ps = [c for c in both.values() if c.members and c.feature == name]
    if not ps:
        raise SystemExit(f"hd: no feature {name} with an upstream")
    if why := next((c.hold for c in ps if c.hold), ""):
        raise SystemExit(f"hd: {name} is held: {why}")
    if left := [f"{c.slug} ({s.kind}: {s.why})" for c in ps if (s := facts.next_step(cfg, every, c)).kind != "card"]:
        raise SystemExit(f"hd: not passed yet: {', '.join(left)}")
    prs = {c.slug: facts.pull(c) for c in ps}
    if None in prs.values():
        raise SystemExit("hd: GitHub did not answer")
    ps = [c for c in ps if publish.takes(c, prs[c.slug])]
    if not ps or all(c.replaced and prs[c.slug]["state"] != "open" for c in ps):
        raise SystemExit(f"hd: {name} has no open PR left to write to")
    return cfg, ps, prs


@facts.one_read()
def card(a) -> None:
    cfg, ps, prs = feature_of(a.feature)
    if bad := next((why for c in ps if c.repo.releases and (why := publish.release_name(c))), ""):
        raise SystemExit(f"hd card: {bad}")
    said, changes = {}, load()[1]
    for c in ps:
        if c.replaced and (said.setdefault(c.slug, publish.replacement(c, [p for f in c.replaced for p in facts.parts(cfg, changes, f)]))) is None:
            raise SystemExit("hd card: GitHub did not answer")
    db = store.connect()
    last = db.execute("SELECT a.spent_why FROM card JOIN approval a ON a.card=card.id WHERE feature=? ORDER BY id DESC LIMIT 1", (a.feature,)).fetchone()
    refusal = last["spent_why"] if last and (last["spent_why"] or "").startswith("refused") else ""
    own = lambda c: {} if c.replaced or c.repo.releases else publish.own(c, facts.beneath(cfg, changes, c), facts.depends(cfg, changes, c))
    cid = publish.card(db, a.feature, [{**publish.package(c, prs[c.slug], said.get(c.slug, "")), **own(c)} for c in ps], cfg.repos, refusal)
    print(publish.render(db, db.execute("SELECT * FROM card WHERE id=?", (cid,)).fetchone(), cfg.repos))


@facts.one_read()
def approve(a) -> None:
    _, ps, prs = feature_of(a.feature)
    at = publish.card_head([publish.package(c, prs[c.slug]) for c in ps])
    if not at.startswith(a.head):
        raise SystemExit(f"hd approve: {a.feature} is at {at[:7]}, not {a.head}: hd card {a.feature}")
    publish.approve(store.connect(), a.feature, at)


def earlier(cfg, db, tag: str) -> list:
    """The releases before this one that have a card and are not published; of no release, none."""
    return [t for p in facts.packages(cfg, facts.changes(cfg)).values() if p.repo.releases and () < facts.numbered(t := facts.tag(p)) < facts.numbered(tag)
            and db.execute("SELECT 1 FROM card WHERE feature=?", (p.feature,)).fetchone() and not (facts.pull(p) or {}).get("merged_at")]


def carry_out(a) -> None:
    db = store.connect()
    c = db.execute("SELECT card.id FROM card JOIN approval a ON a.card=card.id WHERE feature=? AND a.spent_at IS NULL ORDER BY card.id DESC LIMIT 1", (a.feature,)).fetchone()
    if not c:
        raise SystemExit(f"hd publish: {a.feature} has no approved card with steps left")
    cfg = facts.config()
    steps = json.loads(db.execute("SELECT steps_json FROM card WHERE id=?", (c["id"],)).fetchone()[0])
    if off := {s["repo"] for s in steps if not cfg.repos[s["repo"]].drives}:
        raise SystemExit(f"hd publish: hd.yaml does not let this harness drive {', '.join(sorted(off))}")
    if before := earlier(cfg, db, a.feature.removeprefix("release/")):
        raise SystemExit(f"hd publish: {', '.join(before)} comes first: an older release that has a card is published before a newer one")
    code, said = publish.publish(db, c["id"], cfg.repos)
    print(said, flush=True)
    sys.exit(code)


def restart(a) -> None:
    """The orchestrator ends itself; orchestrator.sh starts its successor."""
    import hook
    if store.live_runs(store.connect()):
        raise SystemExit("hd restart: a run is live")
    pid, agent = hook.claude()
    if agent != "orchestrator":
        raise SystemExit("hd restart: this is not the orchestrator")
    write(os.path.join(store.STATE, "restart"), "")
    os.kill(pid, signal.SIGTERM)


def main() -> None:
    p = argparse.ArgumentParser(prog="hd", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--follow", action="store_true")
    p.add_argument("--fetch", action="store_true", help=argparse.SUPPRESS)   # one pass of --follow
    sub = p.add_subparsers(dest="cmd")

    def cmd(name, fn, *args):
        s = sub.add_parser(name)
        for names, kw in args:
            s.add_argument(*names.split(), **kw)
        s.set_defaults(fn=fn)
    one, why = ("slug", {}), ("why", {"nargs": "?", "default": ""})
    gen = (("--unit", {"action": "append", "default": []}), ("--section", {"action": "append"}), ("--npc", {}), ("--at", {}), ("--paths", {"nargs": "*", "default": []}), ("--wikitext", {}), ("--shoptext", {}))
    cmd("show", show, one, ("mode", {"nargs": "?", "choices": ["code", "judge", "plan"]}))
    cmd("new", new, one, ("--track", {"required": True}), ("--title", {"required": True}), ("--priority", {"default": "P2"}), ("--deps", {"nargs": "*", "default": []}),
        ("--feature", {"default": ""}), ("--goal", {"default": ""}), ("--body", {"default": ""}), ("--blocks", {"default": ""}), *gen)
    cmd("criteria", criteria, one, *gen)
    cmd("unit", unit, one, ("unit", {"nargs": "+"}), ("--off", {"action": "store_true"}))
    cmd("measure", measure, ("track", {}), ("--limit", {"type": int, "default": 0}), ("--priority", {"default": "P2"}), ("--wikitext", {}))
    cmd("ready", ready, one, ("--next", {"default": ""}))
    cmd("verdict", verdict, one, ("rows", {}))
    cmd("ask", ask, one, ("text", {}), ("--option", {"action": "append", "required": True}), ("--recommend", {}), ("--propose", {"default": ""}))
    cmd("answered", answered, one)
    cmd("answer", answer, one, ("option", {}), ("words", {"nargs": "?", "default": ""}))
    cmd("hold", hold, ("what", {}), why, ("--lift", {"action": "store_true"}))
    cmd("close", hold, ("what", {}), ("why", {}))
    cmd("replaced", replaced, ("feature", {}), ("by", {"nargs": "*"}))
    cmd("stop", stop, one)
    cmd("define", define, ("track", {}), ("--unit", {"default": ""}), ("--kind", {"default": ""}), ("--source", {"default": ""}), ("--symbol", {"action": "append", "default": []}), ("--of", {"default": ""}))
    cmd("progress", progress, ("track", {"nargs": "?", "default": ""}), ("--todo", {"nargs": "?", "const": True, "default": False}), ("--gaps", {"action": "store_true"}))
    cmd("triage", triage, ("comment", {"type": int}), ("kind", {"choices": ["finding", "ask", "ack"]}), ("slug", {"nargs": "?"}))
    cmd("card", card, ("feature", {}))
    cmd("approve", approve, ("feature", {}), ("head", {}))
    cmd("publish", carry_out, ("feature", {}))
    cmd("restart", restart)
    a = p.parse_args()
    if a.cmd:
        a.fn(a)
    elif a.follow:
        follow()
    else:
        print("\n".join(fetched() if a.fetch else lines()))


if __name__ == "__main__":
    main()
