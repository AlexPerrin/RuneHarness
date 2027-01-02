"""A throwaway world: a server with its upstream and fork, a client, a library, a test server that is one file, and a fake
devtools client. Real git, the real commands, no network."""
import datetime
import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "harness"), str(ROOT / "stack")]

CHECK = """#!/bin/sh
# exit 0 | 1 with FAIL lines | 75
echo "$HD_TREE" >> "$SANDBOX/checked"
: > built.out   # what a check builds stays in its worktree
[ -e down ] && { echo "docker is down"; exit 75; }
[ -e stack.lock ] && grep -qx "$(cat "$SANDBOX/refuses" 2>/dev/null || echo -)" stack.lock && { echo "FAIL build/library the server does not build with it"; exit 1; }
[ -e BAD ] && { echo "FAIL lint/bad BAD exists -> delete it"; exit 1; }
exit 0
"""

class ContainerLog:
    """What docker answers of one container: whether it runs, and its log, each line stamped by a clock that a test may set back."""

    def __init__(self):
        self.lines, self.clock, self.up, self.read = [], 1798024303.0, True, []   # read: the --tail of each look

    def say(self, text: str) -> None:
        self.clock += 0.000123457
        self.lines.append(f"{datetime.datetime.fromtimestamp(self.clock, datetime.timezone.utc):%Y-%m-%dT%H:%M:%S.%f}000Z {text}\n")

    def docker(self, a, **_):
        if a[1] == "inspect":
            return subprocess.CompletedProcess(a, 0, f"{self.up}\n".lower(), "")
        assert a[1:4] == ["logs", "-t", "--tail"], f"the log is read by its place alone: {a}"
        self.read.append(a[4])
        return subprocess.CompletedProcess(a, 0, "".join(self.lines if a[4] == "all" else self.lines[-int(a[4]):]), "")


DEVTOOLS = """
import json, os, sys
for line in sys.stdin:
    m = json.loads(line)
    if "id" not in m: continue
    r = {"tools": [{"name": n, "inputSchema": {"properties": dict.fromkeys(a), "required": ["npcName"] if n == "interact_npc" else []}} for n, a in
         {"interact_npc": ["npcName", "option"], "wait_for": ["condition", "timeoutMs", "textContains", "x", "y", "range", "value", "interfaceId"], "get_dialogue": [], "list_shop": [], "search_interfaces": ["text"], "get_inventory": ["inventoryId"],
          "continue_dialogue": [], "select_option": ["option"], "type_chat": ["text"], "walk_to": ["x", "y"]}.items()]}
    if m["method"] == "tools/call":
        a = m["params"]["arguments"]
        with open(os.environ["SANDBOX"] + "/played", "a") as f: f.write(json.dumps(m["params"]) + "\\n")
        said = open(os.environ["SANDBOX"] + "/dialogue").read()
        if m["params"]["name"] == "wait_for": r = {"met": bool(said)}
        elif m["params"]["name"] == "get_client_state": r = {"worldX": 1, "worldY": 1}
        elif m["params"]["name"] == "get_dialogue": r = {"open": True, "text": said}
        else: r = {"done": True}
        r = {"content": [{"type": "text", "text": json.dumps(r)}]}
    print(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": r}), flush=True)
"""


JUDGED = {"id": "judged", "text": "it reads well", "source": "the user", "judged": "taste"}


def sh(cwd, *args, **kw) -> str:
    r = subprocess.run([str(a) for a in args], cwd=cwd, capture_output=True, text=True, **kw)
    if r.returncode:
        raise AssertionError(f"{args}: {r.stdout}{r.stderr}")
    return r.stdout.strip()


class Sandbox(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        d = self.d = Path(self.tmp.name)
        self.env = {**os.environ, "HD_CONFIG": str(d / "hd.yaml"), "HD_STATE": str(d / "state"), "HD_SLOTS": str(d / "slots"), "GRADLE_USER_HOME": str(d / "gradle"), "SANDBOX": str(d), "HD_EVIDENCE": str(d / "evidence"), "HD_PRIVATE": "",
                    "DESKTOP_DIR": str(d / "desk"), "WINDOWS_SYSTEM32": str(d / "desk/system32"),   # never the machine's desktops
                    "GIT_CONFIG_GLOBAL": str(d / "gitconfig"), "GIT_CONFIG_NOSYSTEM": "1", "PYTHONDONTWRITEBYTECODE": "1"}
        (d / "gitconfig").write_text("[user]\nname=dev\nemail=dev@example.invalid\n[init]\ndefaultBranch=main\n[advice]\ndetachedHead=false\n")
        (d / "dialogue").write_text("Dooooom!")
        (d / "devtools.py").write_text(DEVTOOLS)
        (d / "running").write_text("")
        for name in ("server", "client", "library"):
            self.repo(name)
        sh(self.server, "git", "push", "-q", "fork", "main:staging", env=self.env)
        sh(self.server, "git", "fetch", "-q", "fork", env=self.env)
        self.write_config()
        sh(d, "git", "init", "-q", ".", env=self.env)   # the harness's own checkout, which holds changes/

    def repo(self, name):
        for remote in (f"{name}-up.git", f"{name}-fork.git"):
            sh(self.d, "git", "init", "-q", "--bare", remote, env=self.env)
        p = self.d / name
        sh(self.d, "git", "init", "-q", name, env=self.env)
        (p / "check").write_text(CHECK)
        (p / "check").chmod(0o755)
        (p / "code.txt").write_text("one\ntwo\nthree\n")
        (p / "handlers.txt").write_text("one:op1\n")
        (p / "spawns").mkdir()
        (p / "spawns/a.toml").write_text('npc = "one"\n')   # where the product places what it names: `four` is nowhere
        (p / "symbols.txt").write_text("one\nfour\n")   # what the product names: `one` is in the code, `four` is not yet
        (self.d / "sources").write_text('{"id": "talk:one", "kind": "talk", "source": "wiki One", "symbols": ["one"], "ways": 4, "open": {"receives": 1}}\n{"id": "talk:four", "kind": "talk", "source": "wiki Four", "symbols": ["four"]}\n'
                                        '{"id": "dialogue:Doomsayer", "kind": "dialogue", "source": "wiki Transcript:Doomsayer", "symbols": ["one"], "at": [3, 4, 0], "ways": 1}\n{"id": "dialogue:Absent", "kind": "dialogue", "source": "wiki Transcript:Absent", "symbols": ["four"], "ways": 1}\n'
                                        '{"id": "quest:x", "kind": "quest", "source": "cache quest_x", "symbols": []}\n')   # what the official game is seen to hold
        (p / ".gitignore").write_text(".worktrees/\n")
        if name == "server":
            (p / "stack.lock").write_text("library: none\n")
        self.git(name, "add", ".")
        self.git(name, "commit", "-qm", "base")
        for remote, url in (("origin", f"{name}-up.git"), ("fork", f"{name}-fork.git")):
            self.git(name, "remote", "add", remote, self.d / url)
            self.git(name, "push", "-q", remote, "main")
            self.git(name, "fetch", "-q", remote)
        setattr(self, name, p)

    def write_config(self, **server):
        self.cfg = {
            "drives": ["server", "client"], "agents": 3, "builds": 2, "hold": "P2", "context_limit": 1000,
            "clients": {"desktop": [sys.executable, str(self.d / "devtools.py")], "admin": [sys.executable, str(self.d / "devtools.py")]},
            "repos": {
                "server": {"path": "server", "remote": "fork", "live": "staging", "base": "refs/remotes/origin/main", "upstream": "Up/server", "server": True,
                           "deploy": f'echo "$HD_LIVE" > {self.d}/running', "running": f"cat {self.d}/running", "define": f"cat {self.d}/sources", "spawns": "spawns", "added": 'git grep -o -h -E "[a-z]+(:op[0-9])?" "$HD_LIVE" -- code.txt handlers.txt | sort -u', **server},
                "client": {"path": "client", "remote": "origin", "live": "main", "base": "refs/remotes/origin/main", "prefix": "client", "upstream": "Up/client",
                           "releases": {"code.txt": "app-{tag}.apk", "handlers.txt": "notices.md"}, "build": "echo 243.3"},
                "library": {"path": "library", "remote": "fork", "live": "main", "base": "refs/remotes/origin/main", "server": True, "locked_in": "server",
                            "publish": f'echo "$HD_LIVE" >> {self.d}/published; test ! -e BADSERVER || echo "library: $HD_LIVE" > {self.d}/refuses'}}}
        (self.d / "hd.yaml").write_text(json.dumps(self.cfg))

    def git(self, repo, *args):
        return sh(self.d / repo, "git", *args, env=self.env)

    def hd(self, *args, ok=0):
        return self.run_py("harness/hd.py", *args, ok=ok)

    def land(self, *args, ok=0):
        return self.run_py("harness/land.py", *args, ok=ok)

    def run_py(self, script, *args, ok=0):
        r = subprocess.run([sys.executable, str(ROOT / script), *map(str, args)], capture_output=True, text=True, env=self.env)
        self.assertEqual(r.returncode, ok, f"{script} {args}\n{r.stdout}\n{r.stderr}")
        return r.stdout + r.stderr

    def change(self, slug, track="server", criteria=None, **kw):
        flags = [x for k, v in kw.items() for x in (f"--{k}", *(v if isinstance(v, list) else [v]))]
        self.hd("new", slug, "--track", track, "--title", f"feat: {slug}", *flags)
        if criteria is not False:
            self.agree(slug, criteria or [JUDGED])

    def agree(self, slug, criteria):
        """The criteria as `hd criteria` leaves them: written and committed as agreed."""
        (self.d / "changes" / slug / "criteria.json").write_text(json.dumps(criteria))
        sh(self.d, "git", "add", f"changes/{slug}", env=self.env)
        sh(self.d, "git", "commit", "-qm", f"{slug}: criteria", env=self.env)

    def commit(self, slug, repo="server", branch="", **files) -> str:
        """A dev commit on the change's branch, made in its own worktree as a dev does. files: name (_ for .) = text."""
        branch = branch or f"{'client' if repo == 'client' else 'dev'}/{slug}"
        w = self.d / repo / ".worktrees" / slug
        if not w.exists():
            self.git(repo, "worktree", "add", "-q", "-b", branch, w, "refs/remotes/origin/main")
        for name, text in files.items():
            (w / name.replace("_", ".")).write_text(text)
        sh(w, "git", "add", ".", env=self.env)
        sh(w, "git", "commit", "-qm", f"feat: {slug}", env=self.env)
        return sh(w, "git", "rev-parse", "HEAD", env=self.env)

    def judge(self, slug, ok=True, rows=None):
        f = self.d / "rows.json"
        f.write_text(json.dumps(rows or [{"id": "judged", "ok": ok, "note": "" if ok else "it does not"}]))
        return self.hd("verdict", slug, f)

    def passed(self, slug, track="server", **files):
        self.change(slug, track)
        self.commit(slug, track, **files)
        self.hd("ready", slug)
        self.judge(slug)

    def live(self, repo="server"):
        remote, branch = ("fork", "staging") if repo == "server" else ("origin", "main")
        return sh(self.d / f"{repo}-{'fork' if remote == 'fork' else 'up'}.git", "git", "rev-parse", branch, env=self.env)

    def at_live(self, path, repo="server"):
        return sh(self.d / f"{repo}-{'fork' if repo == 'server' else 'up'}.git", "git", "show", f"{self.live(repo)}:{path}", env=self.env)

    def next(self, slug):
        """The change's line in the list, or ''."""
        return next((" ".join(x.split()) for x in self.hd().splitlines() if f" {slug} " in x.replace("  ", " ") + " "), "")
