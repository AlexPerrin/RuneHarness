"""Claude Code hooks: bind a run to its agent, deny what is not an agent's to do, end a run on its hand-back line, say
when a context is past the limit. stdin: the hook's JSON; stdout: the answer. Wired in .claude/settings.json."""
import fnmatch
import json
import os
import re
import shlex
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import facts  # noqa: E402
import store  # noqa: E402

ROLE = {"code": "dev", "plan": "dev", "judge": "qa"}
BIND = re.compile(r"\bhd(?:\.py)?\s+show\s+([\w.-]+)\s+(code|judge|plan)\b")
USERS_OWN = re.compile(r"\bhd(?:\.py)?\s+(?:approve|close)\b")
PUBLIC = re.compile(r"\bgh\s+(?:pr|issue|release)\s+(?:create|comment|edit|ready|merge|close|reopen|review|upload|delete)\b|\bgh\s+api\b.*(?:-X\s*(?!GET)[A-Z]|--method\s+(?!GET)[A-Z]|\s-[fF]\s|--input)")
PUSH = re.compile(r"\bgit\b[^;|&\n]*\bpush\b[^;|&\n]*")
STACK = re.compile(r"\bstack/(?:server|desktop|mobile|replay)\.py\s+(?:image|up|resume|start)\b")
UP = re.compile(r"\bstack/server\.py\s+up\b\s*(\S*)")
QUOTED = re.compile(r"""(?<!c )(?<!eval )("[^"]*"|'[^']*')""")   # a quoted argument is text; after -c or eval it runs
HEREDOC = re.compile(r"""^(?P<line>[^\n]*<<-?\s*(?P<q>['"]?)(?P<tag>\w+)(?P=q)[^\n]*)\n(?P<body>.*?)(?:^\s*(?P=tag)\s*$|\Z)""", re.M | re.S)
SHELL = re.compile(r"(?:^|[\s|;&(])(?:\S*/)?(?:ba|z|da)?sh(?:\s|$)")
SERIAL = re.compile(r"\bemulator-\d+\b")
MOVES = re.compile(r"\bgit\b(?![^;|&\n]*\s-C\s)[^;|&\n]*\s(?:commit|checkout|switch|reset|merge|rebase|stash|restore|clean|pull|cherry-pick|revert|am|apply)\b")
WALKS = {"find", "fd", "fdfind", "rg", "tree", "du"}   # they walk whatever they are given; the next do when told to
TOLD = {**dict.fromkeys(("grep", "egrep", "fgrep"), re.compile(r"-[a-zA-Z]*[rR]|--(?:dereference-)?recursive$|--directories=recurse$")), "ls": re.compile(r"-[a-zA-Z]*R|--recursive$")}
PATTERN_FIRST = {"fd", "fdfind", "rg", "grep", "egrep", "fgrep"}
PATTERN_GIVEN = re.compile(r"-[a-zA-Z]*[ef]$|--(?:regexp|file)\b|--files$")
BEFORE = {"sudo", "timeout", "time", "nice", "ionice", "nohup", "env", "command", "exec", "xargs", "stdbuf", "do", "then", "else", "if", "elif", "while", "until", "!", "{"}
SCRATCH = re.compile(r"/tmp/claude-\d+/[^\s'\"]*?/scratchpad\b|\bstate/scratch/(?P<run>[\w.*$-][^\s/'\";|&)]*)")   # the session's, or a run's
STACKS = os.environ.get("HD_STACK") or os.path.join(store.ROOT, "state", "stack")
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


def live_push(cmd: str) -> bool:
    """A push that names a live branch of any repo, or every branch."""
    pushes = PUSH.findall(cmd)
    names = "|".join(re.escape(n) for n in {"main", "master", *(r.live for r in facts.config().repos.values())}) if pushes else ""
    return any(re.search(rf"[\s:/+](?:{names})(?=\s|$)|--mirror|--all", p) for p in pushes)


def anothers_mobile(text: str, slug: str) -> str:
    """The mobile a call names when it is another change's: each mobile's directory, mobile-<who>, holds its serial."""
    for serial in set(SERIAL.findall(text)):
        for server in os.listdir(STACKS) if os.path.isdir(STACKS) else ():
            for d in os.listdir(os.path.join(STACKS, server)):
                f = os.path.join(STACKS, server, d, "serial")
                if d.startswith("mobile-") and os.path.exists(f) and open(f).read().strip() == serial and d[7:] not in (slug, f"check-{slug}", f"land-{slug}"):
                    return f"{serial} is the mobile of {d[7:]}, not this run's: start your own (stack/mobile.py start <server> as {slug})"
    return ""


def private() -> list:
    """The user's own RuneLite, never read, on each mount of C: (docker's bind mounts hold a second one)."""
    with open("/proc/mounts") as f:
        drives = {m[1] for m in map(str.split, f) if m[0] == "C:\\134"}
    return [f"{d}/Users/Alex/.runelite" for d in sorted({"/mnt/c", *drives})]


def reaches(root: str, cwd: str) -> bool:
    """A walk from this root (it may hold globs) goes through the user's RuneLite: the root is above it, or in it."""
    root = os.path.normpath(os.path.join(cwd, os.path.expandvars(os.path.expanduser(root)))).split("/**")[0]
    parts = [p for p in os.path.realpath(root).lower().split("/") if p]   # Windows' names have no case
    return any(all(fnmatch.fnmatchcase(own, p) for own, p in zip(d.lower().strip("/").split("/"), parts)) for d in private())


def braces(word: str) -> list:
    m = re.search(r"\{([^{}]*,[^{}]*)\}", word)
    return [w for x in m[1].split(",") for w in braces(word[:m.start()] + x + word[m.end():])] if m else [word]


def simple_commands(text: str):
    """Each simple command a shell would run, as its words; what bash -c, eval and $() run among them."""
    text = HEREDOC.sub(lambda m: m.group(0) if SHELL.search(m.group("line")) else m.group("line") + "\n", text).replace("\\\n", " ")
    lex = shlex.shlex(text, posix=True, punctuation_chars=";|&()<>\n`")
    lex.whitespace, lex.whitespace_split, lex.commenters = " \t\r", True, ""
    words = []
    try:
        for w in lex:
            if set(w) <= set(";|&()<>\n`") and (set(w) & set(";|()\n`") or not w.strip("&")):
                yield words
                words = []
            else:
                words.append(w)
    except ValueError:   # an unclosed quote, as in a comment: what follows it is read line by line
        yield words
        rest = text.splitlines()
        for line in rest if len(rest) > 1 else ():
            yield from simple_commands(line)
        return
    yield words


def walks_private(text: str, cwd: str) -> bool:
    """A shell's recursive search that would go through the user's RuneLite."""
    for words in simple_commands(text):
        if any(walks_private(inner, cwd) for w in words for inner in re.findall(r"\$\((.*)\)|`(.*)`", w, re.S) for inner in inner if inner):
            return True
        i = 0
        while i < len(words) and (os.path.basename(words[i]) in BEFORE or re.match(r"-|\d|\w+=", words[i])):
            i += 1
        if i == len(words):
            continue
        tool, args = os.path.basename(words[i]), words[i + 1:]
        if tool in ("bash", "sh", "zsh", "dash", "eval"):
            at = 0 if tool == "eval" else next((n + 1 for n, a in enumerate(args) if re.match(r"-[a-z]*c$", a)), len(args))
            if walks_private(" ".join(args) if tool == "eval" else "".join(args[at:at + 1]), cwd):
                return True
        if tool in ("cd", "pushd"):
            cwd = os.path.join(cwd, os.path.expandvars(os.path.expanduser(next((a for a in args if not a.startswith("-")), "~"))))
        if tool not in WALKS and not (tool in TOLD and any(TOLD[tool].match(a) for a in args)):
            continue
        if tool == "find":
            while args and re.match(r"-[HLPDO]", args[0]):
                args = args[1:]
            roots = args[:next((n for n, a in enumerate(args) if a[0:1] in ("-", "(", "!")), len(args))]
        else:
            roots = [a for a in args if not a.startswith("-")]
            if tool in PATTERN_FIRST and not any(PATTERN_GIVEN.match(a) for a in args):
                roots = roots[1:]
        if any(reaches(r, cwd) for root in roots or ["."] for r in braces(root)):
            return True
    return False


def anothers_scratch(text: str, r) -> str:
    """The scratch folder a call names when it is not the run's own: the session's is every run's, and runs pick the same names."""
    own = store.scratch(r)
    named = next((m[0] for m in SCRATCH.finditer(text) if m["run"] != os.path.basename(own)), "")
    return named and f"{named} is not this run's: its scratch files go in {own}"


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
    db.execute("UPDATE run SET ended_at=?, end_kind=?, record=? WHERE id=? AND ended_at IS NULL", (store.now(), "handoff" if line.endswith(": handoff") else "handback", line, r["id"]))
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
    if not agent:
        return {}
    cwd = e.get("cwd") or store.ROOT
    if (walks_private(given.get("command", ""), cwd) if tool == "Bash" else
            tool in ("Grep", "Glob") and reaches(os.path.join(given.get("path") or ".", given.get("pattern", "") if tool == "Glob" else ""), cwd)):
        return deny("this search would walk the user's own RuneLite, never read: start it at a repo of hd.yaml or a folder the track's rules name, never /, /mnt or C:")
    db = store.connect()
    r = run_of(db, agent)
    if r and r["ended_at"]:
        return deny(f"this run has ended ({r['end_kind']}). Stop now, with nothing else.")
    if not r:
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
    if STACK.search(cmd) and (c := facts.changes(facts.config()).get(r["change"])) and not facts.agreed(c):
        return deny(f"what done means comes from the sources, with nothing running: write criteria.json, then hd criteria {r['change']}; after it the stack is yours")
    if any(n != r["change"] and not n.startswith(r["change"] + "-") for n in UP.findall(cmd)):
        return deny(f"a server is named after its change, written out, so that it goes when the run ends: stack/server.py up {r['change']} <tree>, or {r['change']}-<more>")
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
    """A run ends on its line. One waiting on a background task is left alone; an idle one is asked once, then it is lost."""
    db = store.connect()
    r = run_of(db, e.get("agent_id"))
    if not r or r["ended_at"]:
        return {}
    line = ((e.get("last_assistant_message") or "").strip().splitlines() or [""])[-1].strip()
    why = unrecorded(r, line)
    if not why:
        end(db, r, line)
    elif not e.get("background_tasks"):
        if not e.get("stop_hook_active"):
            return {"decision": "block", "reason": why}
        db.execute("UPDATE run SET ended_at=?, end_kind='lost', record=? WHERE id=?", (store.now(), line[:200], r["id"]))
    return {}


HANDLERS = {"PreToolUse": pre_tool_use, "PostToolUse": post_tool_use, "SubagentStop": subagent_stop}

if __name__ == "__main__":
    event = json.load(sys.stdin)
    handler = HANDLERS.get(event.get("hook_event_name", ""))
    print(json.dumps(handler(event) if handler else {}))
