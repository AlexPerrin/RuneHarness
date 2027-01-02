#!/usr/bin/env python3
"""The only way onto a live branch (docs/ARCHITECTURE.md "Land"): merge with live, check that merge, replay the scenarios,
push. Nothing is live before the push, which git refuses if live moved. Killed anywhere and run again, it is right.

  land.py <change> [--check]            --check: the same merge and checks, no verdict needed, nothing pushed; what the change's files lack
                                        of upstream's formatting is committed on its branch first
                                        a merge that brings upstream main's commits to live replays every landed change's scenarios too
  land.py <change> --check --propose <file>   the same with the frozen criteria as that file, hd ask's, corrects them: what it passes is not kept for the frozen list
  land.py <package> --check             a PR's package: its head checked as it is, on upstream main and the PRs it builds on, nothing of live in it
  land.py <port> --check                a client change whose release is of an older official build than live's, which never lands: its head as it is, its scenarios replayed
  land.py <release> --check             a release's package: made of live, or of its port, where it has no head or lacks a member, its notes with it,
                                        then built, played as it is used, and its files kept for the card
  land.py <change>... --premise         their scenarios on live with no code, on one server: is there anything to build?
  land.py --from <ref> --repo <repo>    a moved pin, or upstream main: no verdict; every landed change's scenarios replay
  land.py --revert <change> --why <w>   a closed change leaves live
  land.py --deploy <repo>               make what runs equal live
exit 0 landed (or checked) · 1 the change fails, one line each · 75 could not run, nothing recorded about the change
"""
import fnmatch
import argparse
import contextlib
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import facts  # noqa: E402
import ids  # noqa: E402
import publish  # noqa: E402
import room  # noqa: E402
import upstream  # noqa: E402
from facts import git  # noqa: E402
from room import CouldNotRun  # noqa: E402
from store import ROOT, STATE  # noqa: E402

EDITS = "refs/land/"   # + a change: a commit of the merge as its dev left it, its parent the same merge as git made it, that one's the two sides
MERGED, LEFT = "refs/worktree/merged", "refs/worktree/left"   # a worktree's own: the merge with those edits on it, and what a dev found there
MADE_OF = "land.py: "   # a worktree's lock: then the changes it was made for, and <repo>:<commit> for what no change names
FAIL = re.compile(r"^FAIL (?P<rule>\S+) (?P<note>.*)$", re.M)


class NotDue(Exception):
    """Landing is not these changes' step: nothing was done."""


class Refused(Exception):
    """The change fails: [(rule, note)]."""
    def __init__(self, rows):
        super().__init__("\n".join(f"FAIL {r} {n}" for r, n in rows))
        self.rows = rows


class Moved(Exception):
    """The library's live branch moved before the server that is built with it could be pushed: go round again."""


@contextlib.contextmanager
def only_one(name: str):
    """Freed when the process dies. While it is held, its holder stands where the best stands that waits for it (room.queued)."""
    os.makedirs(STATE, exist_ok=True)
    held = os.environ.get("HD_HOLDS", "")
    with open(os.path.join(STATE, f"{name}.lock"), "w") as f:
        room.wait(name, lambda: room.taken(f))
        os.environ["HD_HOLDS"] = f"{held} {name}"
        try:
            yield
        finally:
            os.environ["HD_HOLDS"] = held


def worktree(repo, name: str, at: str, made_of: list) -> str:
    """A detached worktree at a commit, made afresh once what a dev committed in the last one is kept. Git's own
    lock on it says from its first moment what it is made of: once all of that is landed or closed, stack/sweep.py drops it."""
    w = os.path.join(repo.path, ".worktrees", name)
    room.hold(w)   # no sweep takes it while this runs
    keep(w)
    drop(repo, w)
    git(repo.path, "worktree", "add", "-q", "--lock", "--reason", MADE_OF + " ".join(made_of), "--detach", w, at)
    return w


def drop(repo, w: str) -> None:
    """Whatever it holds: it was made from commits, and what a dev commits there is theirs only until its change is over."""
    if os.path.exists(w):
        shutil.rmtree(w)
    git(repo.path, "worktree", "remove", "-f", "-f", w, ok=(0, 128))   # locked, so prune leaves it; 128: git knows of none
    git(repo.path, "worktree", "prune")


def ref(w: str, name: str) -> str:
    return git(w, "rev-parse", "-q", "--verify", f"{name}^{{commit}}", ok=(0, 1, 128))   # 128: a folder git does not know


def tree_of(w: str, start="", changed="") -> str:
    """A tree, with the worktree's own index untouched: its tracked files as they stand, a conflict's with its markers; or that
    of a commit with the changed files of `git diff-tree` put on it."""
    with tempfile.TemporaryDirectory() as d:
        index = {"GIT_INDEX_FILE": os.path.join(d, "index")}
        if start:
            git(w, "read-tree", start, **index)
            rows = [x.split("\t", 1) for x in changed.splitlines()]
            git(w, "update-index", "--index-info", stdin="".join(f"{how.split()[1]} {how.split()[3]}\t{path}\n" for how, path in rows), **index)
        else:
            shutil.copy2(os.path.join(w, git(w, "rev-parse", "--git-path", "index")), index["GIT_INDEX_FILE"])
            git(w, "add", "-u", **index)
        return git(w, "write-tree", **index)


def keep(w: str) -> None:
    """What a dev committed in this worktree since land.py left it, kept as the change's edits of the merge, those of before with it:
    a file they touched is as they have it, any other as the merge had it, before its custom ids were numbered."""
    merged, left = (ref(w, x) for x in (MERGED, LEFT)) if os.path.isdir(w) else ("", "")
    head = left and ref(w, "HEAD")
    if not left or head == left:
        return
    if left == merged and head == ref(w, f"{merged}^^1"):   # refused at the merge, before anything was built there, and no commit since
        dropped = not ref(w, "MERGE_HEAD") and git(w, "rev-parse", "HEAD^{tree}")   # git checkout -f and git merge --abort end the merge
        if tree_of(w) not in (git(w, "rev-parse", f"{left}^{{tree}}"), dropped):
            raise Refused([("land/uncommitted", f"what is typed in {w} is not committed -> git add and commit it there, or git checkout -f there to drop it")])
        return
    tree = tree_of(w, merged, git(w, "diff-tree", "-r", "--no-renames", left, head))
    git(w, "update-ref", EDITS + git(w, "log", "-1", "--format=%B", merged), git(w, "commit-tree", tree, "-p", f"{merged}^", "-m", "The merge as its dev left it"))


def commit(repo, w: str, message: str) -> None:
    """A library's landing commit is dated as the live it stands on: the server's tree names it, so the same merge is the same
    commit, and what the server's check and replay passed at --check stands at the landing."""
    git(w, "add", "-u")
    at = git(w, "log", "-1", "--format=%cI")
    with_date = {"GIT_AUTHOR_DATE": at, "GIT_COMMITTER_DATE": at} if repo.locked_in else {}
    git(w, "commit", "-q", "--allow-empty", "--no-verify", "-m", message, **with_date)
    if ref(w, MERGED):
        git(w, "update-ref", LEFT, "HEAD")


def merge(w: str, commit: str, gamevals=False, key="") -> None:
    """Merge without committing. A conflict in a file of custom ids is resolved by name (ids.union), as is such a file git merged by
    itself into one with a name twice. Then what a dev committed on this merge before is put on it (key: the change)."""
    git(w, "update-ref", "refs/worktree/theirs", commit)   # a conflict's markers name the sides: the same whatever the commits
    git(w, "-c", "rerere.enabled=false", "-c", "merge.conflictStyle=merge", "merge", "--no-ff", "--no-commit", "refs/worktree/theirs", ok=(0, 1))
    for f in git(w, "diff", "--name-only", "--diff-filter=U").splitlines() if gamevals else ():
        if ids.is_ids(f):
            ids.union(w, f)
    if gamevals:
        sides = (git(w, "merge-base", "HEAD", commit), "HEAD", commit)
        ours, theirs = (set(git(w, "diff", "--name-only", sides[0], x).splitlines()) for x in sides[1:])
        for f in sorted(ours & theirs):
            if ids.is_ids(f) and os.path.exists(os.path.join(w, f)) and ids.twice(w, f):
                ids.union(w, f, sides)
    files = git(w, "diff", "--name-only", "--diff-filter=U").splitlines()
    if key:
        files = edited(w, commit, key, files)
    if files:
        there = f"resolve it in {w}, git add and commit there, then run it again" if key.startswith("ref-") or os.path.basename(w).startswith("check-") else f"land.py {key} --check makes this merge for you to resolve"
        raise Refused([("land/conflict", f"{f} conflicts with live -> {there}") for f in files])


def edited(w: str, commit: str, key: str, files: list) -> list:
    """Put the dev's edits on the merge in the worktree, a merge of its own: from the merge they were made on to this one. Returns the
    files still in conflict: one the edits do not answer, one that holds markers, one where the edits conflict with what is new."""
    made = git(w, "commit-tree", tree_of(w), "-p", "HEAD", "-p", commit, "-m", "\n".join(["git's merge", "", *files]))
    edits = ref(w, EDITS + key)
    if edits and subprocess.run(["git", "-C", w, "merge-base", "--is-ancestor", f"{edits}^^2", "HEAD"]).returncode:   # 0: that merge has landed
        tree, *clash = git(w, "merge-tree", "--write-tree", "--name-only", "--no-messages", f"--merge-base={edits}^", made, edits, ok=(0, 1)).splitlines()
        git(w, "read-tree", "-u", "--reset", tree)
        answered = git(w, "log", "-1", "--format=%b", f"{edits}^").splitlines()
        files = clash + [f for f in files if f not in clash and (f not in answered or marked(os.path.join(w, f)))]
        print(f"on the merge, what was committed on it before ({EDITS}{key}): {' '.join(git(w, 'diff', '--name-only', made, tree).split()) or 'nothing'}", file=sys.stderr)
    merged = git(w, "commit-tree", tree_of(w), "-p", made, "-m", key)
    git(w, "update-ref", MERGED, merged)
    if files:
        git(w, "update-ref", LEFT, merged)
    return files


def marked(path: str) -> bool:
    if not os.path.isfile(path):
        return False
    with open(path, "rb") as f:
        return any(line.startswith(b"<<<<<<< ") for line in f)


def run(cmd: str, w: str, within=(), **env) -> str:
    """A check or replay command under the one contract: 0 passed, 1 FAIL lines, anything else could not run. What it says is
    passed on line by line: a landing that is stopped has said it."""
    said = ""
    with subprocess.Popen([*within, "/bin/sh", "-c", cmd], cwd=w, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env={**os.environ, "HD_ROOT": ROOT, **env}) as p:
        try:
            for line in p.stdout:
                said += line
                sys.stderr.write(line)
                sys.stderr.flush()
        except BaseException:   # as subprocess.run does: what is stopped leaves no command behind
            p.kill()
            raise
    if p.returncode == 0:
        return said
    rows = [(m["rule"], m["note"]) for m in FAIL.finditer(said)]
    if p.returncode == 1 and rows:
        raise Refused(rows)
    raise CouldNotRun(f"{cmd}: exit {p.returncode}{'' if p.returncode != 1 else ' and no FAIL line'}\n{said[-600:]}")


def once(repo, w: str, what: str, cmd: str, within=contextlib.nullcontext(), again=False, **env) -> None:
    """A command on the worktree's tree, not run again on a tree it passed (unless `again`: what it built is gone and is needed).
    Each is a line of state/steps.jsonl, for kpi.py."""
    tree = git(w, "rev-parse", "HEAD^{tree}")
    passed = facts.passed(repo, tree, what)
    step = {"at": time.time(), "repo": repo.key, "name": os.path.basename(w), "tree": tree, "step": "check" if what in ("", facts.ALONE, facts.RELEASE) else "replay", "result": "cached"}
    try:
        if os.path.exists(passed) and not again:
            return
        print(f"tree {tree}: {cmd.split()[0]} runs in {w}", file=sys.stderr, flush=True)
        step["result"] = "could not run"
        with within as scope:
            step["at"] = time.time()   # the wait for a build slot is not the step's
            try:
                if n := run(cmd, w, scope or (), HD_TREE=tree, **env).count("@recording after "):
                    step["compared"] = n   # scenarios whose packets matched the official recordings
            except Refused as e:
                step.update(result="refused", rules=[r for r, _ in e.rows])
                raise
        step["result"] = "passed"
        os.makedirs(os.path.dirname(passed), exist_ok=True)
        open(passed, "w").close()
    finally:
        with open(os.path.join(STATE, "steps.jsonl"), "a") as f:
            f.write(json.dumps({**step, "seconds": round(time.time() - step["at"], 1)}) + "\n")


def kept(repo, tree: str) -> str:
    return os.path.join(STATE, "built", repo.key, tree)


def checking(repo, base: str) -> str:
    """The repo's check, told what the tree is compared with where it is a ./check."""
    return f"{repo.check} --base {base}" if repo.check.endswith("./check") else repo.check


def check(cfg, repo, w: str, live: str, again=False) -> None:
    """The repo's own checks, in a build slot. What a passed tree's check built is kept by tree and is in the worktree after
    this, whichever worktree built it; built again only where it is gone, or `again`. Its images are held from here to the deploy."""
    tree = git(w, "rev-parse", "HEAD^{tree}")
    room.hold(tree)
    keep = kept(repo, tree)
    once(repo, w, "", checking(repo, live), room.build(cfg), again or bool(repo.built) and not os.path.exists(keep), HD_LIVE=live)
    if repo.built and not os.path.exists(keep):
        os.makedirs(os.path.dirname(keep), exist_ok=True)
        new = tempfile.mkdtemp(dir=os.path.dirname(keep))
        for f in repo.built:
            shutil.copy2(os.path.join(w, f), new)
        try:
            os.rename(new, keep)
        except OSError:   # another worktree of the same tree kept its own meanwhile
            shutil.rmtree(new)
    for f in repo.built:
        os.makedirs(os.path.dirname(os.path.join(w, f)), exist_ok=True)
        shutil.copy2(os.path.join(keep, os.path.basename(f)), os.path.join(w, f))


def verify(cfg, w: str, repo, live: str, slugs: list, **env) -> None:
    """The scenarios of these changes, replayed. HD_PASSED: what the files of the changes that passed on this tree start with, for a replay that keeps them one by one."""
    plays = {s: [x for x in facts.Change(s, repo, os.path.join(cfg.changes, s), s).criteria if x.get("steps")] for s in slugs}
    plays = {s: p for s, p in plays.items() if p}
    if plays or repo.replay != facts.Repo.replay:   # a command of the repo's own also makes what a run plays on by hand
        passed = facts.passed(repo, git(w, "rev-parse", "HEAD^{tree}"), "-")
        once(repo, w, facts.scenarios(plays), f"{repo.replay} {' '.join(plays)}", HD_LIVE=live, HD_PASSED=passed, HD_CONFIG=facts.CONFIG, HD_RECORDINGS=cfg.recordings, **env)


def push(repo, w: str, live: str) -> bool:
    """The commit point. False: live moved since the merge, so go round again."""
    r = subprocess.run(["git", "-C", w, "push", "-q", repo.remote, f"HEAD:refs/heads/{repo.live}"], capture_output=True, text=True)
    if r.returncode == 0:
        return True
    facts.fetch(repo)
    if facts.live_commit(repo) != live:
        return False
    raise CouldNotRun(f"push to {repo.remote}/{repo.live}: {r.stderr.strip()[-400:]}")


def due(cfg, cs: list) -> str:
    """'' when landing is the step of every one of these changes, as hd derives it now; else whose is not. Asked before the
    wait for the repo's lock and again inside it: what another landing did meanwhile is a fact like any other."""
    fresh = facts.changes(cfg)
    if never := [c.slug for c in cs if facts.never_lands(fresh[c.slug])]:
        return f"{', '.join(never)}: of an older official build than live's, it never lands"
    steps = {c.slug: facts.next_step(cfg, fresh, fresh[c.slug]) for c in cs}
    if all(x.kind == "done" for x in steps.values()):
        return "live already"
    return "; ".join(f"{s}: {x.kind} {x.why}".strip() for s, x in steps.items() if x.kind != "land")


def locked(cfg, repo, w: str, name: str, made_of: list, live: str, slugs: list, check_only: bool) -> None:
    """A library lands with the server built with it: the server's stack.lock names its commit, the server's check and the
    scenarios run on that, and the library is pushed just before the server. Killed between the two, the change is not live
    yet, as no lock names it, and is landed again."""
    server, head = cfg.repos[repo.locked_in], git(w, "rev-parse", "HEAD")
    with room.build(cfg) as scope:
        run(repo.publish, w, scope or (), HD_LIVE=head)

    def lock(sw):
        path = os.path.join(sw, "stack.lock")
        with open(path) as f:
            text, n = re.subn(rf"(?m)^{repo.key}: .*$", f"{repo.key}: {head}", f.read())
        if n != 1:
            raise CouldNotRun(f"{server.key}'s stack.lock has no line of {repo.key}")
        with open(path, "w") as f:
            f.write(text)
        return f"Build with {repo.key} {head[:9]}\n\n{git(w, 'log', '-1', '--format=%s')}"

    def first():
        if not push(repo, w, live):
            raise Moved
    land(cfg, server, f"{repo.key}-{name}"[:80], made_of, lock, lambda _: slugs, check_only, first=first)


def landed(cfg, repo, live: str) -> list:
    """Every change whose scenarios say what live does: under a library, the server's too."""
    server = cfg.repos.get(repo.locked_in)
    return sorted({*facts.landings(repo, live), *(facts.landings(server, facts.live_commit(server)) if server else ())})


def brought(cfg, repo, w: str, live: str) -> list:
    """The newest commits of upstream main that the merge in the worktree holds and live does not. A library is live as far as the
    server's stack.lock names it: one pushed by a landing that was killed before its server's is not."""
    if repo.locked_in:
        server = cfg.repos[repo.locked_in]
        live = facts.lock(server, facts.live_commit(server)).get(repo.key, "")
    return [x for x in git(w, "merge-base", "--all", "HEAD", repo.base, ok=(0, 1)).split() if not facts.is_ancestor(repo, x, live)]


def land(cfg, repo, name: str, made_of: list, build, slugs, check_only=False, of=(), first=lambda: None, back=False) -> str:
    """made_of: worktree()'s; build(worktree) makes the merge and returns its message; slugs(live): the changes whose scenarios replay, and with them
    every landed one's where the merge brings commits of upstream main, whatever branch they came by; first: what is
    done once all passed, before the push; back: a revert, all that may put live on an older official build."""
    given = name
    if not check_only and not repo.drives:
        raise CouldNotRun(f"hd.yaml does not let this harness drive {repo.key}: another one does")
    name = f"{'check' if check_only else 'land'}-{name}"
    with only_one(f"{name}.{repo.key}" if check_only else f"land.{repo.key}"):   # checks push nothing: one at a time only for one change
        while True:
            facts.fetch(repo)
            live = facts.live_commit(repo)
            if not check_only and of and (why := due(cfg, of)):
                raise NotDue(why)
            w = worktree(repo, name, live, made_of)
            message = build(w)
            if repo.gamevals:
                ids.renumber(repo, w, live, CouldNotRun)
            commit(repo, w, message)
            if repo.build and not back and facts.older(repo, build_of := facts.official(repo, git(w, "rev-parse", "HEAD")), live):
                raise Refused([("release/older", f"the merge is of the official build {build_of}, older than live's -> a port to an older build is released from its branch: `feature: release/{build_of}-v<n>`")])
            replayed = slugs(live)
            if new := brought(cfg, repo, w, live):
                replayed = sorted({*replayed, *landed(cfg, repo, live)})
                print(f"brings upstream main's {' '.join(x[:9] for x in new)} to {repo.live}: the scenarios of every landed change replay", file=sys.stderr, flush=True)
            unread = unheld(repo, w, of, live)
            check(cfg, repo, w, live, bool(unread))
            for c, passed in unread:
                if rows := upstream.held(repo, facts.tip(c), since(c, live), w):
                    raise Refused(rows)
                open(passed, "w").close()
            if repo.locked_in:
                try:
                    locked(cfg, repo, w, given, made_of, live, replayed, check_only)
                except Moved:
                    continue
            else:
                verify(cfg, w, repo, live, replayed)
            head = git(w, "rev-parse", "HEAD")
            every = facts.changes(cfg)
            for s in replayed:   # what was replayed here is what progress counts
                if s in every and every[s].repo.key == repo.key and any(x.get("steps") for x in every[s].criteria):
                    facts.set_result(every[s], git(w, "rev-parse", "HEAD^{tree}"), head, True)
            if check_only or repo.locked_in:   # a library was pushed with its server
                break
            first()
            if push(repo, w, live):
                break
    drop(repo, w)
    if not check_only:
        facts.fetch(repo)
        deploy(cfg, repo)
        if repo.define:   # what is live moved: the definition's units are measured on it again. A source that does not answer revises nothing
            subprocess.run([sys.executable, os.path.join(ROOT, "harness", "hd.py"), "define", repo.key])
    return head


def deploy(cfg, repo) -> None:
    """Make what runs equal live. Safe to repeat; hd lists it while the two differ. $HD_BUILT holds what live's check built."""
    if not repo.drives:
        raise CouldNotRun(f"hd.yaml does not let this harness drive {repo.key}: another one does")
    if repo.deploy:
        with only_one(f"deploy.{repo.key}"):
            live = facts.live_commit(repo)
            keep = kept(repo, git(repo.path, "rev-parse", f"{live}^{{tree}}"))
            if repo.built and not os.path.exists(keep):
                w = worktree(repo, "deploy", live, [f"{repo.key}:{live}"])
                check(cfg, repo, w, live)
                drop(repo, w)
            run(repo.deploy, ROOT, HD_LIVE=live, HD_BUILT=keep)


def since(c, live: str) -> str:
    """What a change's own lines and files are told from: what its branch holds of upstream main and of live, where what it builds on landed."""
    return facts.told_from(c.repo, facts.tip(c), live)


def names(w: str, *revs) -> set:
    return set(git(w, "diff", "--name-only", "--no-renames", *revs).splitlines())


def own(w: str, c, at: str) -> set:
    """The change's files on the merge just made: those of its branch since what it builds on and those its dev edited on the merge,
    but to resolve a conflict. What else of upstream main the branch starts at, and live has not merged, is upstream's."""
    edits = names(w, f"{MERGED}^", MERGED) - set(git(w, "log", "-1", "--format=%b", f"{MERGED}^").splitlines())
    return names(w, since(c, git(w, "rev-parse", "HEAD")), at) | edits


def format_branch(c) -> None:
    """What the change's files lack of the repo's formatting, as a commit on its branch, in its dev's worktree too: before the merge
    and in no build slot. What is not committed there stays as it is."""
    repo, at = c.repo, facts.tip(c)
    if not (repo.format and at):
        return
    facts.fetch(repo)
    live = facts.live_commit(repo)
    tree = formatted(repo, repo.path, at, live, names(repo.path, "--diff-filter=d", since(c, live), at))
    if tree == git(repo.path, "rev-parse", f"{at}^{{tree}}"):
        return
    new = git(repo.path, "commit-tree", tree, "-p", at, "-m", "style: format as upstream's check does\n\nCo-Authored-By: Claude <noreply@anthropic.com>")
    trees = [x.splitlines() for x in git(repo.path, "worktree", "list", "--porcelain").split("\n\n")]
    there = [x[0].split(" ", 1)[1] for x in trees if f"branch refs/heads/{c.branch}" in x]
    if there and os.path.isdir(there[0]):
        try:
            git(there[0], "merge", "-q", "--ff-only", new)
        except facts.GitError as e:
            raise Refused([("land/uncommitted", f"{c.branch} is not formatted, and what is not committed in {there[0]} is in the way ({' '.join(str(e).split())}) -> commit it there")])
    else:
        git(repo.path, "update-ref", f"refs/heads/{c.branch}", new, at)
    print(f"{c.branch}: {new[:9]} formats {' '.join(sorted(names(repo.path, at, new)))}", file=sys.stderr, flush=True)


def format_merge(w: str, c, at: str) -> None:
    """The change's files that are not as its branch has them, made by the merge or by its dev there, formatted in the merge."""
    if c.repo.format:
        tree = tree_of(w)
        new = formatted(c.repo, w, tree, git(w, "rev-parse", "HEAD"), names(w, "--diff-filter=d", at, tree) & own(w, c, at))
        if new != tree:
            git(w, "read-tree", "-u", "--reset", new)


def formatted(repo, w: str, at: str, settings: str, files: set) -> str:
    """The tree of a commit, or a tree, with these files as the repo's `format` writes them."""
    if not files:
        return git(w, "rev-parse", f"{at}^{{tree}}")
    return run(f"{repo.format} {at} {settings} {shlex.join(sorted(files))}", w).split()[-1]


def scoped(w: str, c, at: str) -> None:
    """A criterion's paths are all the change may touch: refused on the merge just made, before it is committed."""
    if out := outside(c, names(w, "--cached", "HEAD") & own(w, c, at)):
        git(w, "update-ref", LEFT, MERGED)   # what a dev committed on the merge is taken back there
        raise Refused(out)


def outside(c, files: set) -> list:
    allowed = [g for x in c.criteria for g in x.get("paths", ())]
    return [("scope/path", f"{c.slug}: {f} is outside what the criteria let this change touch ({', '.join(allowed)})") for f in sorted(files) if allowed and not any(fnmatch.fnmatch(f, g) for g in allowed)]


def upstreams(w: str, c, at: str, live: str = "", base: str = "") -> None:
    """A change with a feature goes upstream: what its text alone shows of upstream's rules refuses it, before anything is built. live and
    base are a package's, whose worktree holds nothing of live and whose members may have landed before a rule was written: base is what its own lines are told from."""
    live = live or git(w, "rev-parse", "HEAD")
    if c.feature and c.repo.gamevals and (rows := upstream.text(c.repo, at, base or since(c, live), live, ids.upstream_tool(w))):
        raise Refused(rows)


def unheld(repo, w: str, cs, live: str) -> list:
    """[(change, the file that says it passed)] of those with a feature whose compiled classes were not read yet for this tree. A
    worktree is made afresh, so only a check that runs leaves classes in it: a cached pass is run again for them."""
    tree = git(w, "rev-parse", "HEAD^{tree}")
    out = [(c, os.path.join(STATE, "ok", repo.key, f"{tree}-held-{facts.tip(c)}")) for c in cs if c.feature and repo.gamevals and upstream.kotlin(repo, facts.tip(c), since(c, live))]
    return [(c, f) for c, f in out if not os.path.exists(f)]


def alone(cfg, c) -> str:
    """The head of a PR's package, checked as upstream will have it: what live holds besides is not in it. Or that of a port that never lands,
    with its scenarios. A refusal of the marked head is its failed verdict, so the next step is the dev's; its worktree, with the logs, stays until the next check."""
    repo, head = c.repo, facts.tip(c)
    if not head:
        raise SystemExit(f"{c.slug}: no branch {c.branch}")
    with only_one(f"check-{c.slug}.{repo.key}"):
        every, live = facts.changes(cfg), facts.live_commit(repo)
        if None in [pr for _, pr in facts.bases(cfg, every, c)]:
            raise CouldNotRun("GitHub did not answer: what the head builds on is not known")
        base = facts.told_from(repo, head, *(at for _, at in facts.beneath(cfg, every, c)))
        w = worktree(repo, f"check-{c.slug}", head, [c.slug])
        try:
            upstreams(w, c, head, live, base)
            if c.members:
                once(repo, w, facts.ALONE, repo.alone or checking(repo, base), room.build(cfg), HD_LIVE=live, HD_BASE=base, HD_UPSTREAM=repo.upstream)
            else:
                if out := outside(c, names(w, base, head)):
                    raise Refused(out)
                check(cfg, repo, w, base)
                verify(cfg, w, repo, live, [c.slug])
                open(facts.passed(repo, git(w, "rev-parse", "HEAD^{tree}"), facts.stands_by(c)), "w").close()
        except Refused as e:
            if "HD_PROPOSED" not in os.environ and (r := facts.ready(c)) and r.commit == head == facts.tip(c):   # a proposal's refusal says nothing of the frozen list
                facts.add_verdict(c, False, [{"id": x, "ok": False, "note": n} for x, n in e.rows], "land")
            raise
        drop(repo, w)
    return head


def notes(cfg, c, head: str) -> str:
    """A release's, whose first line is its title: the track's text, and the title of each change landed since the release before it.
    Its judge makes of them the few lines that who uses it reads."""
    tag, (_, at) = facts.tag(c), facts.last_release(cfg, facts.changes(cfg), c, head)
    log = git(c.repo.path, "log", "--first-parent", "--reverse", "--format=%s%x1f%(trailers:key=Change,valueonly,separator=%x2c)", head, *([f"^{at}"] if at else []))
    with open(os.path.join(ROOT, "tracks", c.repo.key, "release-notes.md")) as f:
        return f.read().format(tag=tag, build=tag.partition("-")[0], revision=tag.partition(".")[0],
                               changes="\n".join(f"- {title}" for title, slug in (x.split("\x1f") for x in log.splitlines()) if slug))


def release(cfg, c) -> str:
    """The files and the notes of a release, for its card. Its branch is the commit it is made of: live's, where it stays until a member lands
    that it lacks, or the head of its port to an older official build. A refusal is its failed verdict, or its port's, so the next step is a dev's."""
    repo = c.repo
    if why := publish.release_name(c):
        raise SystemExit(f"{c.slug}: {why}")
    with only_one(f"check-{c.slug}.{repo.key}"):
        facts.fetch(repo)
        git(repo.path, "fetch", "-q", repo.remote, "refs/tags/*:refs/tags/*")
        every = facts.changes(cfg)
        if left := facts.waits(cfg, every, c):
            raise SystemExit(f"{c.slug} waits for {', '.join(left)}")
        port, was = facts.port(every, c), facts.tip(c)
        head = was
        if facts.lacks(cfg, every, c):
            head = facts.tip(port) if port else facts.live_commit(repo)
            os.makedirs(c.dir, exist_ok=True)
            with open(os.path.join(c.dir, "release-notes.md"), "w") as f:
                f.write(notes(cfg, c, head))
            facts.save(c.dir, f"{c.slug}: notes of {head[:9]}")
            git(repo.path, "update-ref", f"refs/heads/{c.branch}", head, was or "0" * 40)
        if not (r := facts.ready(c)) or r.commit != head:
            facts.set_ready(c)
        w = worktree(repo, f"check-{c.slug}", head, [c.slug])
        try:
            if (build := facts.official(repo, head)) != facts.tag(c).partition("-")[0]:
                raise Refused([("release/build", f"{head[:9]} is of the official build {build}, and the release is {facts.tag(c)} -> a release is named by the build of what it is made of: live, or its port")])
            if left := facts.lacks(cfg, every, c):
                raise Refused([("release/members", f"{head[:9]} lacks {left} -> git merge it into {port.branch if port else repo.live}")])
            once(repo, w, facts.RELEASE, f"{checking(repo, head)} --release", room.build(cfg), again=True, HD_LIVE=head)   # again: a worktree is made afresh, and what is played is what is kept
            once(repo, w, facts.PLAYED, f"{repo.replay} --release", again=True, HD_LIVE=head)
        except Refused as e:
            facts.add_verdict(port or c, False, [{"id": x, "ok": False, "note": n} for x, n in e.rows], "land")
            raise
        kept = facts.assets(c)
        shutil.rmtree(kept, ignore_errors=True)
        os.makedirs(kept)
        for name, f in facts.attached(c).items():
            shutil.copy2(os.path.join(w, f), os.path.join(kept, name))
        drop(repo, w)
    return head


def land_change(cfg, c, check_only=False) -> str:
    """A change. A refusal is a failed verdict carrying its lines, so the next step is the dev's."""
    if c.members and c.repo.releases:
        return release(cfg, c)
    if c.members or check_only and facts.never_lands(c):   # a package never to live: main() finds one for --check alone
        return alone(cfg, c)
    if check_only:
        format_branch(c)
    at = facts.tip(c)
    if not at:
        raise SystemExit(f"{c.slug}: no branch {c.branch}")
    if not check_only and (why := due(cfg, [c])):
        raise NotDue(why)

    def build(w):
        upstreams(w, c, at)
        merge(w, at, c.repo.gamevals, c.slug)
        scoped(w, c, at)
        format_merge(w, c, at)
        return f"{c.title}\n\nChange: {c.slug}"
    try:
        return land(cfg, c.repo, c.slug, [c.slug], build, lambda live: [c.slug], check_only, of=[c])
    except Refused as e:
        if not check_only:
            facts.add_verdict(c, False, [{"id": r, "ok": False, "note": n} for r, n in e.rows], "land")
        raise


def land_together(cfg, cs: list) -> str:
    """Several changes of one repo on one check and one replay: each its own commit on live's line, pushed at once. A refusal
    splits them: those it names (a conflict's, a scenario's) land after the rest, and where it names none, or all, half after half."""
    if len(cs) == 1:
        return land_change(cfg, cs[0])
    repo = cs[0].repo
    if len({c.repo.key for c in cs}) != 1:
        raise SystemExit("changes of one repo land together")
    if why := due(cfg, cs):
        raise NotDue(why)
    merging = None

    def build(w):
        nonlocal merging
        for n, merging in enumerate(cs):
            upstreams(w, merging, facts.tip(merging))
            merge(w, facts.tip(merging), repo.gamevals, merging.slug)
            scoped(w, merging, facts.tip(merging))
            format_merge(w, merging, facts.tip(merging))
            if n < len(cs) - 1:
                commit(repo, w, f"{merging.title}\n\nChange: {merging.slug}")
        merging = None
        return f"{cs[-1].title}\n\nChange: {cs[-1].slug}"
    try:
        return land(cfg, repo, "-".join(c.slug for c in cs)[:80], [c.slug for c in cs], build, lambda live: [c.slug for c in cs], of=cs)
    except Refused as e:
        named = {merging.slug} if merging else {n.split(":")[0] for r, n in e.rows if r.startswith("verify/")}
        later = [c for c in cs if c.slug in named]
        if len(later) in (0, len(cs)):
            later = cs[len(cs) // 2:]
        first = [c for c in cs if c not in later]
        print(f"{len(cs)} together refused, {len(first)} land first, then {' '.join(c.slug for c in later)}:\n{e}", flush=True)
        head = ""
        for part in (first, later):
            try:
                head = land_together(cfg, part)
            except Refused as one:
                print(one, flush=True)
        if not head:
            raise
        return head


def premise(cfg, cs: list) -> dict:
    """These changes' scenarios on live as it is, before any code, on one server: slug -> whether they passed. Each result is
    recorded; a change whose criteria a generator wrote and that passes is closed: live already does it."""
    repo = cs[0].repo
    if len({c.repo.key for c in cs}) != 1:
        raise SystemExit("changes of one repo are played together")
    facts.fetch(repo)
    live = facts.live_commit(repo)
    with only_one(f"premise.{repo.key}"):
        w = worktree(repo, "premise", live, [c.slug for c in cs])
        tree = git(w, "rev-parse", "HEAD^{tree}")
        check(cfg, repo, w, live)
        try:
            verify(cfg, w, repo, live, [c.slug for c in cs], HD_PREMISE="1")   # a change's first refused scenario answers for it
            refused = set()
        except Refused as e:
            refused = {n.split(":")[0] for r, n in e.rows if r.startswith("verify/")}
            if not refused:
                raise
        drop(repo, w)
    for c in cs:
        facts.set_result(c, tree, live, c.slug not in refused)
        if c.slug not in refused and all(x.get("generated") for x in c.criteria if x.get("steps")):
            facts.close(c, f"live {live[:9]} already does it: its generated scenarios pass with no code")
    return {c.slug: c.slug not in refused for c in cs}


def land_ref(cfg, repo, ref: str) -> str:
    """A pin or upstream main, with no run: its checks and every landed change's scenarios stand in for the verdict."""
    at, name = git(repo.path, "rev-parse", "--verify", f"{ref}^{{commit}}"), "ref-" + re.sub(r"\W+", "-", ref)

    def build(w):
        merge(w, at, repo.gamevals, name)
        return f"Merge {ref} {at[:9]}"
    return land(cfg, repo, name, [f"{repo.key}:{at}"], build, lambda live: landed(cfg, repo, live))


def revert(cfg, c, why: str) -> str:
    def build(w):
        sha = facts.landings(c.repo, git(w, "rev-parse", "HEAD")).get(c.slug)
        if not sha:
            raise SystemExit(f"{c.slug} is not on {c.repo.live}")
        git(w, "revert", "--no-commit", "-m", "1", sha, ok=(0, 1))
        if files := git(w, "diff", "--name-only", "--diff-filter=U"):
            raise Refused([("land/conflict", f"{f}: the revert conflicts with what landed since") for f in files.splitlines()])
        return f"Revert {c.title}\n\n{why}\n\nReverts-Change: {c.slug}"
    return land(cfg, c.repo, f"revert-{c.slug}", [c.slug], build, lambda live: [], back=True)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("change", nargs="*")
    p.add_argument("--check", action="store_true")
    p.add_argument("--propose", metavar="FILE")
    p.add_argument("--premise", action="store_true")
    p.add_argument("--from", dest="ref")
    p.add_argument("--repo")
    p.add_argument("--revert", metavar="CHANGE")
    p.add_argument("--deploy", metavar="REPO")
    p.add_argument("--why", default="closed by the user")
    a = p.parse_args()
    if sum(map(bool, (a.change, a.ref, a.revert, a.deploy))) != 1 or bool(a.ref) != bool(a.repo) or (a.check and len(a.change) != 1) or (a.premise and not a.change) or (a.propose and not a.check):
        p.error("one of: <change> [--check [--propose <file>]] | <change> <change>... | --from <ref> --repo <repo> | --revert <change> | --deploy <repo>")
    os.environ.pop("HD_PROPOSED", None)   # a proposal is played by the check that names it, and nothing lands on one
    cfg = facts.config()
    every = facts.changes(cfg)
    os.environ["HD_PLACE"] = facts.turn(cfg, every, a.change or [a.revert], not (a.check or a.premise))   # its locks, its build and its replay's clients all go by it
    try:
        if a.deploy:
            deploy(cfg, cfg.repos[a.deploy])
            return 0
        if a.ref:
            head = land_ref(cfg, cfg.repos[a.repo], a.ref)
        else:
            cs = [{**(facts.packages(cfg, every) if a.check else {}), **every}.get(s) for s in a.change or [a.revert]]
            if None in cs:
                p.error(f"no change {' '.join(a.change or [a.revert])}")
            c = cs[0]
            if a.propose and c.members:
                p.error("a package's criteria are standing: none is proposed")
            if a.check and not c.members and (why := facts.edited(c)):
                raise Refused([("criteria/frozen", why)])
            if a.propose:
                facts.propose(c, a.propose)
            if a.premise:
                for slug, passed in premise(cfg, cs).items():
                    print(f"{slug}: " + ("its scenarios pass on live with no code: nothing to build" if passed else "its scenarios are refused on live: there is something to build"))
                return 0
            head = revert(cfg, c, a.why) if a.revert else land_change(cfg, c, a.check) if len(cs) == 1 else land_together(cfg, cs)
    except NotDue as e:
        print(f"nothing landed: {e}")
        return 0 if str(e) == "live already" else 1
    except Refused as e:
        print(e)
        return 1
    except (CouldNotRun, facts.GitError) as e:
        print(f"could not run: {e}")
        return 75
    tree = git(cfg.repos[a.repo].path if a.ref else c.repo.path, "rev-parse", f"{head}^{{tree}}")
    if a.propose:
        print(f"played as {a.propose} corrects the frozen list, which is not checked by it: hd ask {c.slug} ... --propose {a.propose}, then --check again, which plays nothing again on this tree if the answer took the file as it is")
    print(f"{'checked' if a.check else 'landed'} {head} tree {tree}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
