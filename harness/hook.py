"""Claude Code hooks: bind a run to its agent, deny what is not an agent's to do, end a run on its hand-back line, say
when a context is past the limit. stdin: the hook's JSON; stdout: the answer. Wired in .claude/settings.json, where
`onFailure: block` refuses a call whose PreToolUse hook fails."""
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import apart  # noqa: E402
import facts  # noqa: E402
import store  # noqa: E402

ROLE = {"code": "dev", "plan": "dev", "judge": "qa"}
BIND = re.compile(r"\bhd(?:\.py)?\s+show\s+([\w.-]+)\s+(code|judge|plan)\b")
USERS_OWN = re.compile(r"\bhd(?:\.py)?\s+(?:approve|close)\b")
PUBLIC = re.compile(r"\bgh\s+(?:pr|issue|release)\s+(?:create|comment|edit|ready|merge|close|reopen|review|upload|delete)\b|\bgh\s+api\b.*(?:-X\s*(?!GET)[A-Z]|--method\s+(?!GET)[A-Z]|\s-[fF]\s|--input)")
PUSH = re.compile(r"\bgit\b[^;|&\n]*\bpush\b[^;|&\n]*")
STACK = re.compile(r"\bstack/(?:server|desktop|mobile|replay)\.py\s+(?:image|up|resume|start)\b")
UP = re.compile(r"\bstack/server\.py\s+up\b\s*(\S*)")
DESKTOP = re.compile(r"\bstack/desktop\.py[ \t]+(?:start|stop)[ \t]+([^\s;&|]+)(?:[ \t]+admin\b)?(?:[ \t]+as[ \t]+([^\s;&|]+))?")
QUOTED = re.compile(r"""(?<!c )(?<!eval )("[^"]*"|'[^']*')""")   # a quoted argument is text; after -c or eval it runs
HEREDOC = re.compile(r"""^(?P<line>[^\n]*<<-?\s*(?P<q>['"]?)(?P<tag>\w+)(?P=q)[^\n]*)\n(?P<body>.*?)(?:^\s*(?P=tag)\s*$|\Z)""", re.M | re.S)
SHELL = re.compile(r"(?:^|[\s|;&(])(?:\S*/)?(?:ba|z|da)?sh(?:\s|$)")
TOP = "(?:" + "|".join(re.escape(os.path.dirname(apart.OWN[:m.end()])) for m in re.finditer(r"/[^/]+", apart.OWN)) + r")/?\*?"   # the root, or a folder on the way to the user's own RuneLite
# A command that walks folders, with such a folder as a word of its own.
WALK = re.compile(rf"(?:^|[;|&(`\n])[ \t]*(?:find|du|rg|grep(?=[^;|&\n]*\s-\w*[rR])|ls(?=[^;|&\n]*\s-\w*R))\s(?:[^;|&\n]*\s)?(?P<top>{TOP})(?=[\s;|&)`]|$)")
SERIAL = re.compile(r"\bemulator-\d+\b")
MOVES = re.compile(r"\bgit\b(?![^;|&\n]*\s-C\s)[^;|&\n]*\s(?:commit|checkout|switch|reset|merge|rebase|stash|restore|clean|pull|cherry-pick|revert|am|apply)\b")
SCRATCH = re.compile(r"/tmp/claude-\d+/[^\s'\"]*?/scratchpad\b|\bstate/scratch/(?P<run>[\w.*$-][^\s/'\";|&)]*)")   # the session's, or a run's
CRITERIA = r"""[^\s'"();|&<>=]*\bchanges/([\w.-]+)/criteria\.json"""
# What a command shows of a write to a criteria.json: a redirect, tee or sed -i, the last word of cp or mv, Python's open and write_text. hd and land.py refuse what it does not show.
REWRITES = [re.compile(x) for x in (rf"""(?:>\|?\s*|\btee\b[^;|&\n]*\s|\bsed\b(?=[^;|&\n]*\s-\w*i)[^;&\n]*\s)['"]?{CRITERIA}""", rf"""\b(?:cp|mv)\b[^;|&\n]*\s['"]?{CRITERIA}['"]?[ \t]*(?=$|[;|&)\n])""",
                                    rf"""\bopen\(\s*['"]{CRITERIA}['"]\s*,\s*['"](?:[wax]|r\+)""", rf"""['"]{CRITERIA}['"]\)\.write_text""",
                                    rf"""\b(?P<v>\w+)\s*=\s*['"]{CRITERIA}['"](?s:.*?)\bopen\(\s*(?P=v)\s*,\s*['"](?:[wax]|r\+)""")]
STACKS = os.path.join(store.STATE, "stack")
LINE = re.compile(r"^(?P<slug>[\w.-]+): (?P<what>ready [0-9a-f]{7,40}|PASS|FAIL|filed [\w.-]+|ask|handoff)$")


def commands(text: str) -> str:
    """What a shell would run: a heredoc fed to a non-shell and a quoted argument are data."""
    text = HEREDOC.sub(lambda m: m.group(0) if SHELL.search(m.group("line")) else m.group("line") + "\n", text)
    return QUOTED.sub("", text)


def claude() -> tuple:
    """The nearest claude process above this one: (pid, the agent it runs), or (0, '')."""
    pid = os.getppid()
    while pid > 1:
        try:
            argv = open(f"/proc/{pid}/cmdline", "rb").read().decode(errors="replace").split("\0")
            if os.path.basename(argv[0]) == "claude":
                return pid, next((argv[i + 1] for i, a in enumerate(argv[:-1]) if a == "--agent"), "")
            pid = int(open(f"/proc/{pid}/status").read().split("PPid:")[1].split()[0])
        except (OSError, IndexError, ValueError):
            break
    return 0, ""


def transcript(e: dict) -> str:
    if e.get("agent_transcript_path"):
        return e["agent_transcript_path"]
    return os.path.join(os.path.dirname(e.get("transcript_path", "")), e.get("session_id", ""), "subagents", f"agent-{e['agent_id']}.jsonl") if e.get("agent_id") else e.get("transcript_path", "")


def context_tokens(path: str) -> int:
    """The context's size from the transcript's last usage record."""
    try:
        with open(path, "rb") as f:
            f.seek(max(0, os.path.getsize(path) - 262144))
            for line in reversed(f.read().decode(errors="replace").splitlines()):
                if '"usage"' in line and (u := json.loads(line).get("message", {}).get("usage")):
                    return sum(u.get(k, 0) for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
    except (OSError, ValueError):
        pass
    return 0


def waits(e: dict) -> bool:
    """A background task the stopping agent started still runs. The event lists the whole session's, the agent itself among them;
    what the agent started is in its own transcript."""
    started = set()
    with open(transcript(e)) as f:
        for line in f:
            if '"toolUseResult"' in line and isinstance(r := json.loads(line).get("toolUseResult"), dict):
                started |= {r.get("backgroundTaskId"), r.get("taskId"), r.get("agentId")}   # a command, a monitor, an agent
    return any(t["id"] in started for t in e.get("background_tasks") or ())


def live_push(cmd: str) -> bool:
    """A push that names a live branch of any repo, or every branch."""
    pushes = PUSH.findall(cmd)
    names = "|".join(re.escape(n) for n in {"main", "master", *(r.live for r in facts.config().repos.values())}) if pushes else ""
    return any(re.search(rf"[\s:/+](?:{names})(?=\s|$)|--mirror|--all", p) for p in pushes)


def anothers_mobile(text: str, slug: str) -> str:
    """The mobile a call names when it is another change's: its directory, <server>/mobile-<who>, or <server>/mobile when started
    for no other than its server, holds its serial. <change>-<more> is that change's too, the longest that is one."""
    named = set(SERIAL.findall(text))
    for f in glob.glob("*/mobile*/serial", root_dir=STACKS) if named else ():
        server, mobile, _ = f.split(os.sep)
        name = mobile[len("mobile-"):] or server
        who = max((c for c in os.listdir(facts.config().changes) if f"{name}-".startswith(f"{c}-")), key=len, default=name)
        try:
            with open(os.path.join(STACKS, f)) as up:
                serial = up.read().strip()
        except FileNotFoundError:   # stopped since it was listed
            continue
        if serial in named and who not in {slug, f"land-{slug}", *facts.checks(slug)}:
            return f"{serial} is the mobile of {who}, not this run's: start your own (stack/mobile.py start <server> as {slug})"
    return ""


def anothers_scratch(text: str, r) -> str:
    """The scratch folder a call names when it is not the run's own: the session's is every run's, and runs pick the same names."""
    own = store.scratch(r)
    named = next((m[0] for m in SCRATCH.finditer(text) if m["run"] != os.path.basename(own)), "")
    return named and f"{named} is not this run's: its scratch files go in {own}"


def rewritten(tool: str, given: dict) -> str:
    """The change whose criteria a call edits in place, once they are agreed and there is code: from then an answer alone changes them."""
    named = re.findall(CRITERIA + "$", given.get("file_path") or "") if tool in ("Edit", "Write") else \
        [m[m.re.groups] for x in REWRITES for m in x.finditer(given.get("command", ""))] if tool == "Bash" else []
    all = facts.changes(facts.config()) if named else {}
    return next((s for s in named if s in all and facts.agreed(all[s]) and facts.own_code(all, all[s])), "")


def deny(why: str) -> dict:
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": why}}


def run_of(db, agent):
    return db.execute("SELECT * FROM run WHERE agent_id=?", (agent,)).fetchone() if agent else None


def unrecorded(r, line: str) -> str:
    """'' when the hand-back line is backed by what it claims, else what is missing."""
    m = LINE.match(line)
    if not m or m["slug"] != r["change"]:
        return f"hand back exactly one line, {r['change']}: ready <sha> | PASS | FAIL | filed <slug> | ask | handoff"
    cfg = facts.config()
    all = facts.changes(cfg)
    c, what = {**all, **facts.packages(cfg, all)}.get(r["change"]), m["what"].split()
    if not c or what[0] == "handoff":
        return ""
    if what[0] == "ready":
        mark = facts.ready(c)
        return "" if mark and mark.commit.startswith(what[1]) and mark.commit == facts.tip(c) else f"{c.branch}'s tip is not marked: hd ready {c.slug}"
    if what[0] in ("PASS", "FAIL"):
        v = facts.current_verdict(c)
        landed = facts.landing(cfg, c) if not c.members else ""
        return "" if (what[0] == "PASS" and landed) or (v and v.data["ok"] == (what[0] == "PASS")) else f"no such verdict on the current mark: hd verdict {c.slug} <rows.json>"
    if what[0] == "ask":
        return "" if any(not a.get("answer") for a in c.asks) else f"no open question: hd ask {c.slug}"
    if what[1] in c.members and facts.landing(cfg, all[what[1]]):
        return f"{what[1]} has landed, {c.slug} does not wait for it: go on"
    return "" if what[1] in (*c.deps, *c.members) else f"{c.slug} does not wait for {what[1]} (hd new --blocks {c.slug} makes it): a change filed beside yours does not end your run, go on"


def end(db, r, line: str) -> None:
    store.end_run(db, r["id"], "handoff" if line.endswith(": handoff") else "handback", line)
    facts.save(os.path.join(facts.config().changes, r["change"]), line)   # what the run wrote there: criteria, texts, a hand-off


def pre_tool_use(e: dict) -> dict:
    agent, tool, given = e.get("agent_id"), e.get("tool_name"), e.get("tool_input", {})
    cmd = commands(given.get("command", "")) if tool == "Bash" else ""
    if USERS_OWN.search(cmd) and (agent or claude()[1] == "orchestrator"):
        return deny("hd approve and hd close are the user's own")
    if agent and PUBLIC.search(cmd):
        return deny("a write to GitHub is published only by an approved card")
    if (agent or claude()[1] == "orchestrator") and live_push(cmd):
        return deny("a live branch moves only by harness/land.py")
    top = WALK.search(cmd) or (tool in ("Grep", "Glob") and re.fullmatch(f"(?P<top>{TOP})", given.get("path") or ""))
    if top:
        return deny(f"this searches {top['top']} and all below it: the whole disk, or the folders above the user's own RuneLite, which no agent reads. "
                    f"Search where the thing can be: {store.ROOT}, a repo in ~/src, ~/.cache")
    if not agent:
        return {}
    db = store.connect()
    r = run_of(db, agent)
    if r and r["ended_at"]:
        return deny(f"this run has ended ({r['end_kind']}). Stop now, with nothing else.")
    if not r:
        if tool in ("Bash", "Grep", "Glob") and apart.visible():   # a run bound before this session could be asked ends as it began
            return deny("this session sees the user's own RuneLite, which no agent reads: do nothing else and say so. No agent works in it until it is started again "
                        "through harness/apart.py: the orchestrator by `hd restart` once no run is live, the driver by harness/driver.sh")
        if m := BIND.search(cmd):
            cfg = facts.config()
            all = facts.changes(cfg)
            if m[1] not in all and m[1] not in facts.packages(cfg, all):
                return deny(f"no change {m[1]}: run the `hd show` you were given, as it was written")
            live = next((x for x in store.live_runs(db) if x["change"] == m[1]), None)
            if live:
                return deny(f"{m[1]} already has a live {live['role']} run. Stop now, with nothing else.")
            store.start_run(db, m[1], ROLE[m[2]], m[2], claude()[0], agent, transcript(e))
        return {}
    if why := anothers_mobile(json.dumps(given), r["change"]):
        return deny(why)
    if why := anothers_scratch(given.get("command") or given.get("file_path") or "", r):   # the whole command: a script in a heredoc writes too
        return deny(why)
    if MOVES.search(cmd) and os.path.realpath(e.get("cwd") or store.ROOT) == os.path.realpath(store.ROOT) and not re.search(r"(?:^|[;&|]\s*)cd\s", cmd):
        return deny("git here would move the harness's own checkout: work in the change's worktree (cd there, or git -C it); the harness commits its folders itself")
    if slug := rewritten(tool, given):
        return deny(f"{slug}'s criteria are frozen and it has code: they change by an answer alone, a route too. Write the corrected entries, whole, to a file in {store.scratch(r)}; "
                    f"harness/land.py {slug} --check --propose <file> plays them, hd ask {slug} ... --propose <file> asks for them")
    edits = tool in ("Edit", "Write") and f"/.worktrees/{r['change']}/" in os.path.realpath(given.get("file_path") or "")
    if (edits or STACK.search(cmd)) and (c := facts.changes(facts.config()).get(r["change"])) and not facts.agreed(c):
        return deny(f"what done means comes from the sources, with nothing running and no code yet: write criteria.json in {c.dir}, then hd criteria {r['change']}; after it the code and the stack are yours")
    if any(n != r["change"] and not n.startswith(r["change"] + "-") for n in UP.findall(cmd)):
        return deny(f"a server is named after its change, written out, so that it goes when the run ends: stack/server.py up {r['change']} <tree>, or {r['change']}-<more>")
    if any(who != r["change"] if who else n != r["change"] and not n.startswith(r["change"] + "-") for n, who in DESKTOP.findall(cmd)):
        return deny(f"a desktop on a server not named after its change is started, and stopped, as the change's, so that it goes when the run ends and no other's does: stack/desktop.py start|stop <server> [admin] as {r['change']}")
    if tool == "SubagentHandback":
        line = (given.get("message", "").strip().splitlines() or [""])[-1].strip()
        if why := unrecorded(r, line):
            return deny(why)
        end(db, r, line)
    return {}


def post_tool_use(e: dict) -> dict:
    limit, tokens = facts.config().context_limit, context_tokens(transcript(e))
    if tokens < limit:
        return {}
    if not e.get("agent_id"):
        say = f"Your context is at {tokens} tokens, past {limit}: spawn nothing more, and once hd shows no live run, hd restart." if claude()[1] == "orchestrator" else ""
    else:
        db = store.connect()
        r = run_of(db, e["agent_id"])
        say = r and not r["ended_at"] and (f"Your context is at {tokens} tokens, past {limit}. Hand off now: commit your work, stop the processes you started, "
                                           f"write what is done and what is left to handoff.md in the change's folder, then hand back exactly: {r['change']}: handoff")
    return {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": say}} if say else {}


def subagent_stop(e: dict) -> dict:
    """A run ends on its line. One waiting on a background task of its own is left alone; an idle one is asked once, then it is lost."""
    db = store.connect()
    r = run_of(db, e.get("agent_id"))
    if not r or r["ended_at"]:
        return {}
    line = ((e.get("last_assistant_message") or "").strip().splitlines() or [""])[-1].strip()
    why = unrecorded(r, line)
    if not why:
        end(db, r, line)
    elif not waits(e):
        if not e.get("stop_hook_active"):
            return {"decision": "block", "reason": why}
        store.end_run(db, r["id"], "lost", line[:200])
    return {}


HANDLERS = {"PreToolUse": pre_tool_use, "PostToolUse": post_tool_use, "SubagentStop": subagent_stop}

if __name__ == "__main__":
    event = json.load(sys.stdin)
    handler = HANDLERS.get(event.get("hook_event_name", ""))
    print(json.dumps(handler(event) if handler else {}))
