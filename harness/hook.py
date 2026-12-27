"""Claude Code hooks (docs/ARCHITECTURE.md §12, §13): bind the orchestrator session and each run, end a run on its
one-line hand-back, deny the user's two commands to agents, refuse an agent another change's mobile or desktop, put
each run's shell in its scope with its own directory and device, tell a run or the session when its context passes the limit. stdin: the hook's JSON; stdout: the answer. Wired in .claude/settings.json."""
import functools
import glob
import json
import os
import re
import shlex
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import act  # noqa: E402
import observe  # noqa: E402
import store  # noqa: E402
from store import ROOT, event, now  # noqa: E402

BRIEF = re.compile(r"state/briefs/(\d+)\.md")
DENY = re.compile(r"\bhd(\.py)?\s+(approve|close)\b")
QUOTED = re.compile(r"""(?<!c )(?<!eval )("[^"]*"|'[^']*')""")   # a quoted argument is text (a grep pattern, a title); after -c or eval it runs
HEREDOC = re.compile(r"""^(?P<line>[^\n]*<<-?\s*(?P<q>['"]?)(?P<tag>\w+)(?P=q)[^\n]*)\n(?P<body>.*?)(?:^\s*(?P=tag)\s*$|\Z)""", re.M | re.S)
SHELL = re.compile(r"(?:^|[\s|;&(])(?:\S*/)?(?:ba|z|da)?sh(?:\s|$)")


def commands(text: str) -> str:
    """The command text a shell runs: a heredoc body fed to a non-shell (python3 -, cat > file) is data and a quoted
    argument is text (a grep pattern, a title); a heredoc into a shell, or a quote after -c or eval, runs."""
    text = HEREDOC.sub(lambda m: m.group(0) if SHELL.search(m.group("line")) else m.group("line") + "\n", text)
    return QUOTED.sub("", text)
HD = f"python3 {ROOT}/harness/hd.py"


def devices(change):
    """The devices the ups' records name (state/<slug>/serial, up.json's desktops) of every other change than this one:
    {number: its serial, or None for a desktop}; an emulator is its console port N and its adb port N+1. Then the change's own serial."""
    others, own, serial = {}, set(), None
    for d in glob.glob(os.path.join(store.STATE, "*", "")):
        slug, found = os.path.basename(d[:-1]), {}
        try:
            with open(d + "serial") as f:
                s = f.read().strip()
            n = int(s.rpartition("-")[2])
            found = {n: s, n + 1: s}
            serial = s if slug == change else serial
        except (OSError, ValueError):
            pass
        try:
            with open(d + "up.json") as f:
                found |= {int(x.rpartition(":")[2]): None for x in json.load(f).get("desktops", "").split()}
        except (OSError, ValueError):
            pass
        if slug == change:
            own |= set(found)
        else:
            others |= found
    return {n: s for n, s in others.items() if n not in own}, serial


# a git, hd or grep command (its quoted arguments included) says a device's name and drives none
SAYS = re.compile(r"""(?:^|(?<=[;&|\n(]))\s*(?:git|gh|grep|rg|(?:python3\s+)?\S*hd(?:\.py)?)\s(?:"[^"]*"|'[^']*'|[^;&|\n"'])*""")
PIPED = re.compile(r"\|\s*(?:\S*/)?(?:python3?|xargs|(?:ba|z|da)?sh)\b")
IMPORT = re.compile(r"(?:\bimport|\bfrom|\s-m)\s+(\w[\w., ]*)")
TALKS = re.compile(r"adb|devtools|mcp|localhost|127\.0\.0\.1|desktop|port\b", re.I)   # beside one of these a number is a port


@functools.cache
def tracked(d) -> set:
    """The names git tracks in a directory, itself and not below: one git call however many scripts of it are read."""
    return set(subprocess.run(["git", "-C", d, "ls-files", "-z", "--", ":(glob)*"], capture_output=True, text=True).stdout.split("\0"))


def committed(path) -> bool:
    """Code of a checkout (a track script, a suite with its fixtures), not a run's helper: a device's name in it is a default or data."""
    return os.path.relpath(path, ROOT).split(os.sep)[0] in ("harness", "tracks", "tests", "mcp") or os.path.basename(path) in tracked(os.path.dirname(path))


def names(text, others, cwds, env, seen, path=(), script=None):
    """The other change's device a text names, with the file that names it: the text itself, then every helper script it
    runs or imports, each read the same way (committed code is not). Variables the text assigns are filled in. A path is
    looked for from the directories the chain of scripts is in (cwds: the call's and each cd), beside the script that
    says it and in the directories that script names; a bare name, a module's too, also in those the scripts before it
    name (path, as sys.path). Only the few bare names meet that growing list, and no path is looked up twice (seen): the hook answers within its timeout."""
    env = {**env, **{k: v.strip("\"'") for k, v in re.findall(r"""\b(\w+)=("[^"\n]*"|'[^'\n]*'|[^\s;&|]+)""", text)}}
    text = re.sub(r"\$\{?(\w+)\}?", lambda m: env.get(m[1], m[0]), text)
    for n, serial in others.items():
        if (serial and re.search(rf"\b{serial}\b", text)) or (re.search(rf"(?<![\w.]){n}(?![\w.])", text) and TALKS.search(text)):
            return serial or f"desktop port {n}", None
    words = {os.path.expanduser(w) for w in re.split(r"""[\s"'`;&|<>()=,\[\]{}]+""", text) if w}
    into = {os.path.expanduser(w) for w in re.findall(r"\bcd\s+[\"']?([^\s;&|\"']+)", text)}
    modules = {m.split()[0].replace(".", "/") + ".py" for g in IMPORT.findall(text) for m in re.split(r",|\bimport\b", g) if m.split()}
    paths = lambda ws, dirs: dict.fromkeys(os.path.normpath(os.path.join(d, w)) for w in ws for d in dirs)   # an absolute word is one path
    isdirs = lambda ws: filter(os.path.isdir, paths(ws, near))
    near = [os.path.dirname(script), *cwds] if script else cwds
    cwds = list(dict.fromkeys([*cwds, *isdirs(into)]))
    slashed = {w for w in words if "/" in w}
    near = list(dict.fromkeys([*near, *cwds, *isdirs(slashed)]))
    path = list(dict.fromkeys([*near, *path]))
    bare = {w for w in words - slashed if w.endswith((".py", ".sh"))} | modules
    for p in paths(slashed, near) | paths(bare, path):
        if p in seen:
            continue
        seen.add(p)
        if not os.path.isfile(p) or ((q := os.path.realpath(p)) != p and q in seen):
            continue
        p = q
        seen.add(p)
        with open(p, "rb") as f:
            if not p.endswith((".py", ".sh")) and f.read(2) != b"#!":
                continue
            f.seek(0)
            body = f.read().decode(errors="replace")
        hit = None if committed(p) else names(body, others, cwds, env, seen, path, p)
        if hit:
            return hit[0], hit[1] or p
    return None


def foreign(e, change, others):
    """Why this tool call is refused: it names another change's mobile or desktop. None: it does not."""
    ti = e.get("tool_input", {})
    if not others:
        return None
    if e.get("tool_name") == "Bash":
        text = ti.get("command", "")
        if not PIPED.search(text):
            text = SAYS.sub(lambda m: m[0] if "$(" in m[0] or "`" in m[0] else "", text)
        hit = names(text, others, [e.get("cwd") or os.getcwd()], {**os.environ, "HD_DIR": ""}, set())
    else:
        hit = next(((str(v), None) for v in (ti.get("serial"), ti.get("port")) if v and (v in others.values() or str(v) in map(str, others))), None)
    if not hit:
        return None
    where = f" (named in {hit[1]})" if hit[1] else ""
    return (f"{hit[0]}{where} is the device of another change's up. " + (f"Yours are in state/{change}/ (serial, up.json's desktops), once track.sh up made them. " if change else "")
            + "Take the device from there, never written in a script; a text that only mentions it is read or written with the Read, Grep, Write and Edit tools.")


def claude_pid():
    """The nearest ancestor that is the claude process: (pid, start) or None."""
    pid = os.getppid()
    while pid > 1:
        try:
            argv0 = open(f"/proc/{pid}/cmdline", "rb").read().split(b"\0")[0].decode()
            if os.path.basename(argv0) == "claude":
                return pid
            pid = int(open(f"/proc/{pid}/status").read().split("PPid:")[1].split()[0])
        except (OSError, IndexError, ValueError):
            return None
    return None


def context_tokens(path) -> int:
    """The context size from the transcript's last usage record (input + cache read + cache creation)."""
    try:
        with open(path, "rb") as f:
            f.seek(max(0, os.path.getsize(path) - 262144))
            for line in reversed(f.read().decode(errors="replace").splitlines()):
                if '"usage"' not in line:
                    continue
                u = json.loads(line).get("message", {}).get("usage")
                if u:
                    return u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0) + u.get("cache_creation_input_tokens", 0)
    except (OSError, ValueError):
        pass
    return 0


def run_of(db, agent_id):
    return db.execute("SELECT * FROM run WHERE agent_id=? AND ended_at IS NULL", (agent_id,)).fetchone()


def agent_of(pid, e):
    """The agent a session runs: the claude process's own `--agent <name>` (the fact for every SessionStart source, which
    a compact or resume event may lack), else the event's agent_type."""
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            argv = f.read().decode(errors="replace").split("\0")
    except OSError:
        argv = []
    for i, a in enumerate(argv):
        if a == "--agent" and i + 1 < len(argv):
            return argv[i + 1]
        if a.startswith("--agent="):
            return a.split("=", 1)[1]
    return e.get("agent_type")


def session_start(e):
    """A top-level session binds: a session row with the claude pid, its role (`orchestrator` when that process runs
    `--agent orchestrator`; any other top-level session in this checkout is the driver, the user's chat) and the
    definition it loaded. One process owns one live row: a SessionStart of the row's own process again (compact, resume,
    clear of the same id) changes nothing, so its started_at and role stay; a session whose nearest claude already owns
    another live row is nested (a claude run inside a session) and gets none, unless it is that process's /clear. A
    resumed session id in a new process rebinds its row (live again, its drain cleared) only once the old process is
    gone; while that one lives the row stays its."""
    pid = claude_pid()
    if not pid:
        return {}
    db = store.connect()
    start = observe.pid_start(pid)
    mine = db.execute("SELECT * FROM session WHERE session_id=?", (e["session_id"],)).fetchone()
    if mine and mine["ended_at"] is None and (mine["pid"], mine["pid_start"]) == (pid, start):
        return {}
    if mine and mine["ended_at"] is None and observe.alive(mine["pid"], mine["pid_start"]):
        return {}
    other = db.execute("SELECT id FROM session WHERE pid=? AND pid_start=? AND session_id!=? AND ended_at IS NULL", (pid, start, e["session_id"])).fetchone()
    if other:
        if e.get("source") != "clear":
            return {}
        db.execute("UPDATE session SET ended_at=?, end_kind='exit' WHERE id=?", (now(), other["id"]))
    role = "orchestrator" if agent_of(pid, e) == "orchestrator" else "driver"
    db.execute("INSERT INTO session(pid, pid_start, session_id, definition, started_at, role) VALUES (?,?,?,?,?,?) "
               "ON CONFLICT(session_id) DO UPDATE SET pid=excluded.pid, pid_start=excluded.pid_start, definition=excluded.definition, "
               "started_at=excluded.started_at, role=excluded.role, ended_at=NULL, end_kind=NULL, drain_at=NULL, drain_why=NULL",
               (pid, start, e["session_id"], act.definition_blob(), now(), role))
    return {}


def session_end(e):
    """A session's row ends on its own process's SessionEnd only: a nested or resumed claude ending under the same
    session id (another process) leaves it open."""
    db = store.connect()
    pid = claude_pid()
    db.execute("UPDATE session SET ended_at=?, end_kind='exit' WHERE session_id=? AND ended_at IS NULL AND (? IS NULL OR pid=?)",
               (now(), e["session_id"], pid, pid))
    return {}


def agent_transcript(e) -> str:
    """The subagent's transcript file: beside the session's, under <session id>/subagents/."""
    if e.get("agent_transcript_path"):
        return e["agent_transcript_path"]
    if e.get("transcript_path") and e.get("session_id") and e.get("agent_id"):
        return os.path.join(os.path.dirname(e["transcript_path"]), e["session_id"], "subagents", f"agent-{e['agent_id']}.jsonl")
    return ""


def bind(db, agent, run_id, transcript=""):
    """An agent that names its brief (or its record line) is the run's agent; the run starts then. Its transcript path is
    recorded so the pass can see the agent die in its console (observe.runs)."""
    if db.execute("UPDATE run SET agent_id=?, started_at=?, transcript=? WHERE id=? AND agent_id IS NULL AND ended_at IS NULL",
                  (agent, now(), transcript, run_id)).rowcount:
        r = run_of(db, agent)
        event(db, "started", r["change"], r["id"], f"{r['role']} agent {agent}")
        return r
    return None


def tool_text(e) -> str:
    ti, name = e.get("tool_input", {}), e.get("tool_name")
    return ti.get("command", "") if name == "Bash" else ti.get("message", "") if name == "SubagentHandback" else ti.get("file_path", "")


def end(db, r, line, m, tpath=""):
    """The run ends on its record line: end_kind handback (or handoff), its usage recorded (peak context, the first-edit
    measure), its scope stopped, a pass started."""
    import kpi
    tpath = tpath or r["transcript"] or ""
    db.execute("UPDATE run SET ended_at=?, end_kind=?, record=?, usage_json=?, transcript=? WHERE id=?",
               (now(), "handoff" if m.group(2) == "handoff" else "handback", line,
                json.dumps({"context_tokens": context_tokens(tpath), "first_edit": kpi.measure(tpath)}), tpath, r["id"]))
    event(db, "ended", r["change"], r["id"], line)
    act.stop_scope(r["id"])
    act.tick_later()


def session_role():
    """The role of the top-level session this hook runs in: orchestrator, driver, or None where none is bound."""
    r = store.connect().execute("SELECT role FROM session WHERE pid=? AND ended_at IS NULL", (claude_pid() or 0,)).fetchone()
    return r and r["role"]


def pre_tool_use(e):
    """`hd approve` is the user's own → deny; `hd close` is too, except in the driver's session, which runs it on the
    user's word in its chat. Every agent's Bash command runs with
    HD_AGENT exported: its shell descends from the session's claude, and hd refuses the session's own commands there; and
    with state/ as git's ceiling: git in a run's directory, where no repo is, finds none instead of this checkout. A
    call that names another change's mobile or desktop, itself or in a script it runs, is refused. In
    a run: bind on the first read of its brief; every Bash command runs after `hd scope <run>` so its processes sit in
    the run's scope, with HD_DIR the run's own directory (act.run_dir) and ANDROID_SERIAL its change's mobile (`none`
    without one: adb would take the only one connected)."""
    ti, name, text = e.get("tool_input", {}), e.get("tool_name"), tool_text(e)
    if name == "Bash" and any(m[2] == "approve" or e.get("agent_id") or session_role() != "driver" for m in DENY.finditer(commands(text))):
        db = store.connect()
        r = run_of(db, e.get("agent_id")) if e.get("agent_id") else None
        event(db, "denied", r["change"] if r else None, r["id"] if r else None, text[:200])
        store.alert(db, "denied", f"{r['id'] if r else 'orchestrator'}:approve-close", text[:200])
        return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                       "permissionDecisionReason": "hd approve is the user's own command (typed with !), and hd close is theirs or the driver's on their word"}}
    agent = e.get("agent_id")
    if not agent:
        return {}
    marked = lambda pre="": {"hookSpecificOutput": {"hookEventName": "PreToolUse", "updatedInput": {
        **ti, "command": f"export HD_AGENT={agent} GIT_CEILING_DIRECTORIES={shlex.quote(act.STATE)}; {pre}{ti['command']}"}}} if name == "Bash" else {}
    refuse = lambda why: {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": why}}
    db = store.connect()
    r = run_of(db, agent)
    if not r:
        gone = db.execute("SELECT * FROM run WHERE agent_id=? AND end_kind IN ('close','stop') ORDER BY id DESC LIMIT 1", (agent,)).fetchone()
        if gone:   # the run ended under the agent: nothing it does counts
            why = "its change was closed by the user" if gone["end_kind"] == "close" else "the orchestrator stopped it"
            return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                           "permissionDecisionReason": f"run {gone['id']} ended: {why}. Stop now, with no hand-back and nothing else."}}
        m = BRIEF.search(text)
        r = bind(db, agent, int(m.group(1)), agent_transcript(e)) if m else None
        if not r:   # an agent of no run, such as a run's reader: no up is its
            why = foreign(e, None, devices(None)[0])
            return refuse(why) if why else marked()
    if name == "SubagentHandback":   # the hand-back as a tool call: its message is the line
        line = text.strip().splitlines()[-1].strip() if text.strip() else ""
        m = store.RECORD.match(line)
        if m and int(m.group(1)) == r["id"]:
            end(db, r, line, m, os.path.join(os.path.dirname(e["transcript_path"]), e["session_id"], "subagents", f"agent-{agent}.jsonl"))
            return {}
        return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                       "permissionDecisionReason": f"Hand back exactly one line and nothing beside it: run {r['id']}: <record>, as the brief's last section says."}}
    if name != "Bash" and not name.startswith("mcp__osrs-devtools-"):
        return {}
    others, serial = devices(r["change"])
    why = foreign(e, r["change"], others)
    if why:
        return refuse(why)
    own = act.run_dir(r["id"])
    os.makedirs(own, exist_ok=True)
    return marked(f'export HD_DIR={shlex.quote(own)} ANDROID_SERIAL={serial or "none"} WSLENV="ANDROID_SERIAL${{WSLENV:+:$WSLENV}}"; {HD} scope {r["id"]}; ')   # WSLENV: adb.exe sees the variables it lists


def post_tool_use(e):
    """Context past hd.yaml context_limit: a run is told once to hand off; the orchestrator session drains."""
    import yaml
    limit = yaml.safe_load(open(os.path.join(ROOT, "hd.yaml")))["context_limit"]
    agent = e.get("agent_id")
    path = e["transcript_path"]
    if agent:
        path = os.path.join(os.path.dirname(path), e["session_id"], "subagents", f"agent-{agent}.jsonl")
        db = store.connect()
        m = BRIEF.search(tool_text(e))
        if m and not run_of(db, agent):
            bind(db, agent, int(m.group(1)))
    tokens = context_tokens(path)
    if tokens < limit:
        return {}
    db = store.connect()
    if not agent:
        if db.execute("UPDATE session SET drain_at=?, drain_why='context limit' WHERE session_id=? AND ended_at IS NULL AND drain_at IS NULL",
                      (now(), e["session_id"])).rowcount:
            event(db, "drain", None, None, f"context at {tokens} tokens: spawn nothing, hd restart once no run is live")
        return {}
    r = run_of(db, agent)
    if not r or db.execute("SELECT 1 FROM event WHERE kind='context' AND run=?", (r["id"],)).fetchone():
        return {}
    event(db, "context", r["change"], r["id"], f"{tokens} tokens")
    return {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext":
            f"Your context is at {tokens} tokens, past the limit of {limit}. Hand off now: commit your work on your dev branch, "
            f"stop the processes you started, write evidence/{r['change']}/handoff.md (what is done, what is left, where things are), "
            f"then hand back exactly: run {r['id']}: handoff"}}


def subagent_stop(e):
    """The last line is the run's record → end the run (its scope stopped, a pass started). No record: a run with a
    background task pending is waiting for it (its notification resumes the agent), left alone; an idle one is asked
    once for the line, and a second idle stop ends the run without a record."""
    db = store.connect()
    msg = (e.get("last_assistant_message") or "").strip()
    line = msg.splitlines()[-1].strip() if msg else ""
    m = store.RECORD.match(line)
    r = run_of(db, e.get("agent_id")) or (m and bind(db, e.get("agent_id"), int(m.group(1)), agent_transcript(e)))
    if not r:
        return {}
    if m and int(m.group(1)) == r["id"]:
        end(db, r, line, m, e.get("agent_transcript_path", ""))
        return {}
    elif e.get("background_tasks"):
        return {}
    elif not e.get("stop_hook_active"):
        return {"decision": "block", "reason": f"Hand back exactly one line and nothing beside it: run {r['id']}: <record>, as the brief's last section says."}
    else:
        db.execute("UPDATE run SET ended_at=?, end_kind='console' WHERE id=?", (now(), r["id"]))
        event(db, "ended", r["change"], r["id"], f"no hand-back line: {line[:120]}")
    act.stop_scope(r["id"])
    act.tick_later()
    return {}


HANDLERS = {"SessionStart": session_start, "SessionEnd": session_end, "PreToolUse": pre_tool_use,
            "PostToolUse": post_tool_use, "SubagentStop": subagent_stop}


def main() -> None:
    e = json.load(sys.stdin)
    handler = HANDLERS.get(e.get("hook_event_name", ""))
    print(json.dumps(handler(e) if handler else {}))


if __name__ == "__main__":
    main()
