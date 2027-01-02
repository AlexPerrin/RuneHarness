import hashlib
"""A feature's package to its card, the user's approval and the publish, by the real commands over a fake `gh`."""
import json
import os
import shutil
import subprocess
import sys
import unittest

import yaml

from tests.sandbox import ROOT, Sandbox, sh

GH = r"""#!/usr/bin/env python3
import json, os, sys
d = os.environ["SANDBOX"]; a = sys.argv[1:]
if a[:2] == ["release", "upload"]:
    if os.path.exists(d + "/refuse"): sys.exit(1)
    open(d + "/uploads", "a").write(" ".join([a[2], os.path.basename(a[3]), a[5]]) + "\n"); sys.exit(0)
method, url = a[a.index("-X") + 1], a[a.index("-X") + 2]
data = json.load(sys.stdin) if "--input" in a else None
S = d + "/github.json"
s = json.load(open(S)) if os.path.exists(S) else {"pr": None, "comments": [], "writes": [], "check": "success", "releases": [{"id": 9, "tag_name": "243.3-v1", "draft": False, "published_at": "then"}]}
kill = open(d + "/kill").read().split() if os.path.exists(d + "/kill") else []   # when, method: the publish dies around that write
def die(when):
    if kill == [when, method]: os.remove(d + "/kill"); os.kill(os.getppid(), 9); sys.exit(1)
die("before")
fail = json.load(open(d + "/unanswered")) if os.path.exists(d + "/unanswered") else {}   # part of a url: [status, body], one for each read
for part, answers in fail.items():
    if method == "GET" and part in url and answers:
        code, body = answers.pop(0)
        json.dump(fail, open(d + "/unanswered", "w"))
        if code: print(f"HTTP/2.0 {code} X\r\n\r\n" + json.dumps(body), end="")
        sys.exit(1)
def out(code, body, save=True):
    if save: 
        with open(S, "w") as f: json.dump(s, f)
    die("after")
    print(f"HTTP/2.0 {code} X\r\n\r\n" + json.dumps(body), end=""); sys.exit(0 if code < 400 else 1)
if method != "GET":
    if os.path.exists(d + "/refuse"): out(422, {"message": "refused"})
    s["writes"].append([method, url.split("/", 3)[-1] if "repos" in url else url, data])
if url.endswith("/releases") and method == "POST":
    s["releases"].append({"id": 1, "tag_name": data["tag_name"], "draft": True, "published_at": None}); out(201, s["releases"][-1])
if "/releases?" in url: out(200, s["releases"])
if url.endswith("/releases/1"): s["releases"][-1].update(draft=False, published_at="now"); out(200, s["releases"][-1])
if url.endswith("/pulls") and method == "POST":
    branch = data["head"].split(":")[1]
    pr = {"number": 7 if branch == "feat/x" else 8, "state": "open", "draft": True, "title": data["title"], "body": data["body"], "merged_at": None, "node_id": "N7" if branch == "feat/x" else "N8",
               "head": {"sha": os.popen(f"git -C {d}/server-fork.git rev-parse " + data["head"].split(":")[1]).read().strip()}}
    if branch == "feat/x": s["pr"] = pr
    else: s.setdefault("parts", {})[branch] = pr
    out(201, pr)
for branch, pr in s.get("parts", {}).items():   # the PRs of the features that replace feat/x
    if f"/pulls?head=AlexPerrin:{branch}&" in url: out(200, [pr])
    if url.endswith(f"/pulls/{pr['number']}"):
        if method == "PATCH": pr.update(data)
        out(200, pr)
if "/issues/8/comments" in url:
    if method == "POST": s.setdefault("comments8", []).append({"id": 800, "body": data["body"], "user": {"login": "AlexPerrin"}, "created_at": "2026-12-25"}); out(201, s["comments8"][-1])
    out(200, s.get("comments8", []))
if "/pulls/8/comments?" in url: out(200, [])
if "/pulls?" in url: out(200, [s["pr"]] if s["pr"] and ("/server/" not in url or ":feat/x&" in url) else [])
if url.endswith("/pulls/7") and method == "PATCH": s["pr"].update(data); out(200, s["pr"])
if url.endswith("/pulls/7"): out(200, s["pr"])
if url.endswith("/issues/7/comments") and method == "POST":
    s["comments"].append({"id": 100 + len(s["comments"]), "body": data["body"], "user": {"login": "AlexPerrin", "type": "User"}, "created_at": f"2026-12-25T0{len(s['comments'])}", "html_url": "u"})
    out(201, s["comments"][-1])
if "/issues/7/comments?per_page=100&page=" in url: n = 100 * int(url.rsplit("=", 1)[1]); out(200, s["comments"][n - 100:n])
if "/issues/7/comments?per_page=100&since=" in url: out(200, s["comments"])
if "/pulls/7/comments?" in url: out(200, [])
if "/check-runs?" in url: out(200, {"check_runs": [{"id": 5, "name": "build", "status": "completed", "conclusion": s["check"]}] if s["check"] else []})
if "/actions/workflows?" in url and "workflows" in s: out(200, {"workflows": s["workflows"]})
if "/check-runs/5/annotations" in url: out(200, s.get("annotations", []))
if url.endswith("/actions/jobs/5/logs"): out(200, s["log"]) if "log" in s else out(404, {})
if url.endswith("/status"): out(200, {"statuses": []})
if url == "graphql": next(p for p in (s["pr"], *s.get("parts", {}).values()) if p["node_id"] == data["variables"]["id"])["draft"] = False; out(200, {"data": {}})
out(404, {})
"""


class Publish(Sandbox):
    def setUp(self):
        super().setUp()
        (self.d / "bin").mkdir()
        (self.d / "bin/gh").write_text(GH)
        (self.d / "bin/gh").chmod(0o755)
        self.env["PATH"] = f"{self.d}/bin:{os.environ['PATH']}"

    def publish(self, ok=0):
        """hd publish, as the command runs, with no wait between two reads."""
        r = subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, {str(ROOT / 'harness')!r}); import publish, hd; publish.wait = lambda s: print('waited'); hd.main()",
                            "publish", "feat/x"], capture_output=True, text=True, env=self.env)
        self.assertEqual(r.returncode, ok, r.stdout + r.stderr)
        return r.stdout + r.stderr

    def github(self):
        return json.loads((self.d / "github.json").read_text())

    def package(self, texts=True):
        """A landed member, and its package marked and passed."""
        self.change("x", feature="feat/x")
        self.commit("x", a_txt="1\n")
        self.hd("ready", "x")
        self.judge("x")
        self.assertIn("members not landed: x", self.next("pr-feat-x-server"))
        self.land("x")
        d = self.d / "changes/pr-feat-x-server"
        d.mkdir(parents=True)
        (d / "criteria.json").write_text('[{"id": "judged", "text": "claims hold", "source": "upstream"}]')
        if texts:
            (d / "pr-title.txt").write_text("feat: x\n")
            (d / "pr-body.md").write_text("## Summary\nx\n")
            (d / "pr-comment.md").write_text("Did x.\n")
        self.assertIn('Agent(dev, "hd show pr-feat-x-server code")', self.next("pr-feat-x-server"))
        head = self.commit("pr-feat-x-server", branch="feat/x", a_txt="1\n")
        self.hd("ready", "pr-feat-x-server")
        self.land("pr-feat-x-server", "--check")
        self.judge("pr-feat-x-server")
        return head

    def test_a_package_has_no_card_until_its_head_passed_alone(self):
        slug = "pr-feat-x-server"
        self.passed("other", o_txt="1\n")
        self.land("other")   # on live, and in no head of feat/x
        self.package()
        ran = lambda: (self.d / "checked").read_text().split()
        head = self.commit(slug, BAD="1\n")
        self.hd("ready", slug)
        before = len(ran())
        self.assertIn(f"land.py {slug} --check", self.next(slug))
        self.assertTrue(self.next(slug).startswith("check "), self.next(slug))   # before any judge
        self.judge(slug)
        self.assertIn("has not passed alone on upstream main", self.hd("card", "feat/x", ok=1))
        self.assertIn(f"{head}: not passed", self.hd("show", slug))
        self.write_config(alone='test ! -e "$SANDBOX/down" || exit 75; ./check --base "$HD_BASE"')
        (self.d / "down").write_text("")
        self.land(slug, "--check", ok=75)
        self.assertTrue(self.next(slug).startswith("check "), "a host's fault says nothing about the head")
        (self.d / "down").unlink()
        self.assertIn("FAIL lint/bad", self.land(slug, "--check", ok=1))
        self.assertEqual(ran()[before:], [self.git("server", "rev-parse", f"{head}^{{tree}}")])   # the head as it is
        self.assertIn("lint/bad", self.next(slug))
        self.assertIn(f'Agent(dev, "hd show {slug} code")', self.next(slug))
        self.hd("card", "feat/x", ok=1)
        w = self.d / "server/.worktrees" / slug
        sh(w, "git", "rm", "-q", "BAD", env=self.env)
        head = self.commit(slug, b_txt="1\n")
        self.hd("ready", slug)
        for _ in range(2):   # a tree that passed is not built again
            self.assertIn(f"checked {head}", self.land(slug, "--check"))
        self.assertEqual(ran()[before + 1:], [self.git("server", "rev-parse", f"{head}^{{tree}}")])
        self.assertNotIn("o.txt", self.git("server", "ls-tree", "--name-only", head))
        self.assertIn(f'Agent(qa, "hd show {slug} judge")', self.next(slug))
        self.assertIn(f"{head}: PASSED", self.hd("show", slug))
        self.judge(slug)
        self.assertIn(f"push {head[:7]}", self.hd("card", "feat/x"))
        self.commit(slug, c_txt="1\n")
        self.hd("card", "feat/x", ok=1)
        self.land(slug, ok=2)   # and it never lands

    def moves(self, new: str, *args) -> list:
        """What the command says when feat/x moves to `new` right after its first read of a branch head, after its second, and so on to
        its last."""
        real, old, out = shutil.which("git"), self.git("server", "rev-parse", "feat/x"), []
        fake, left = self.d / "bin/git", self.d / "reads-left"
        while True:
            left.write_text(str(len(out) + 1))
            fake.write_text(f"""#!/bin/sh
{real} "$@"; code=$?
case "$*" in *for-each-ref*refs/heads*|*rev-parse*refs/heads/*) if [ -e {left} ]; then
  n=$(($(cat {left}) - 1)); echo $n > {left}
  [ $n = 0 ] && rm {left} && {real} -C {self.server} update-ref refs/heads/feat/x {new}
fi;; esac
exit $code
""")
            fake.chmod(0o755)
            r = subprocess.run([sys.executable, str(ROOT / "harness/hd.py"), *args], capture_output=True, text=True, env=self.env)
            fake.unlink()
            self.git("server", "update-ref", "refs/heads/feat/x", old)
            if left.exists():   # it has fewer reads than that
                return out
            out.append(r.stdout + r.stderr)

    def test_a_branch_that_moves_inside_a_pass_gets_a_line_of_one_head_and_an_unjudged_head_no_card_and_no_approval(self):
        slug = "pr-feat-x-server"
        head = self.package()
        new = self.commit(slug, c_txt="1\n")   # what a run commits meanwhile: no mark, no check, no verdict
        self.git("server", "update-ref", "refs/heads/feat/x", head)
        said = self.moves(new)
        self.assertTrue(said)
        for x in said:
            self.assertIn(f"card     feat/x @{head[:7]} is ready to draw", x)
            self.assertNotIn(new[:7], x)
        drawn = self.moves(new, "card", "feat/x")
        self.assertTrue(drawn)
        for x in drawn:
            self.assertIn(f"push {head[:7]}", x)
            self.assertNotIn(new[:7], x)
        self.git("server", "update-ref", "refs/heads/feat/x", new)
        self.assertIn(f"Agent(dev, \"hd show {slug} code\")", self.next(slug))
        for at in (head, new):
            self.assertIn("is not marked ready", self.hd("card", "feat/x", ok=1))
            self.assertIn("is not marked ready", self.hd("approve", "feat/x", at[:7], ok=1))
        self.hd("ready", slug)
        self.assertIn("has not passed alone", self.hd("approve", "feat/x", new[:7], ok=1))
        self.land(slug, "--check")
        self.assertIn("no verdict", self.hd("approve", "feat/x", new[:7], ok=1))
        self.judge(slug)
        self.assertIn(f"is at {new[:7]}, not {head[:7]}", self.hd("approve", "feat/x", head[:7], ok=1))   # the card there is of the head before
        self.assertIn(f"is at {head[:7]}, not {new}", self.hd("approve", "feat/x", new[:7], ok=1))
        self.hd("card", "feat/x")
        self.hd("approve", "feat/x", new[:7])

    def test_a_head_without_a_landed_members_commit_is_its_devs_run_and_never_a_check_a_judge_or_a_card(self):
        slug, w = "pr-feat-x-server", self.d / "server/.worktrees/pr-feat-x-server"
        lacks = lambda sha, member: (self.assertIn(f'Agent(dev, "hd show {slug} code")', self.next(slug)), self.assertIn(f"lacks {member} ({sha[:7]}", self.next(slug)),
                                     self.assertIn(f"lacks {member}", self.hd("card", "feat/x", ok=1)), self.assertIn(f"lacks {member}", self.hd("ready", slug, ok=1)))
        def member(name, code):   # on live, off what live has
            self.change(name, feature="feat/x", deps="x")
            self.git("server", "worktree", "add", "-q", "-b", f"dev/{name}", f".worktrees/{name}", "fork/staging")
            sha = self.commit(name, code_txt=code)
            self.hd("ready", name)
            self.judge(name)
            self.land(name)
            return sha
        pick = lambda sha: sh(w, "git", "cherry-pick", sha, env=self.env)
        self.package()
        self.assertIn("card feat/x", self.next("feat/x"))
        y = member("y", "one\ntwo\nY\n")   # after the mark and the verdict
        lacks(y, "y")
        pick(y)
        self.hd("ready", slug)
        self.assertTrue(self.next(slug).startswith("check "), self.next(slug))   # held under another id
        z = member("z", "one\ntwo\nZ\n")   # the same line: y applied to the head no longer changes nothing
        lacks(z, "z")
        (w / "code.txt").write_text("one\ntwo\nadapted\n")
        before = int(self.git("server", "log", "-1", "--format=%ct", z)) - 1
        sh(w, "git", "commit", "-qa", "-C", z, env={**self.env, "GIT_COMMITTER_DATE": f"{before} +0000"})   # as a pick whose conflict was resolved, after the clock stepped back
        self.hd("ready", slug)
        self.assertTrue(self.next(slug).startswith("check "), self.next(slug))
        sh(w, "git", "reset", "-q", "--hard", "HEAD~1", env=self.env)
        self.commit(slug, code_txt="one\ntwo\nZ\n")   # the whole of z, in a commit of another name
        self.hd("ready", slug)
        self.assertTrue(self.next(slug).startswith("check "), self.next(slug))

    def test_a_members_commit_upstream_main_holds_by_a_squash_is_not_lacking_whatever_the_next_does_to_its_lines(self):
        slug, w = "pr-feat-x-server", self.d / "server/.worktrees/pr-feat-x-server"
        self.package()
        self.change("s", feature="feat/x", deps="x")
        self.git("server", "worktree", "add", "-q", "-b", "dev/s", ".worktrees/s", "fork/staging")
        first = self.commit("s", code_txt="one\ntwo\nS\n")
        self.commit("s", code_txt="one\ntwo\nS, more\n")
        sh(self.d / "server/.worktrees/s", "git", "commit", "-q", "--amend", "-m", "feat: s, more", env=self.env)   # a name of its own
        second = self.git("server", "rev-parse", "dev/s")
        self.hd("ready", "s")
        self.judge("s")
        self.land("s")
        x = self.git("server", "rev-parse", "feat/x")

        def main(code, **files):   # upstream main's next commit, and the package's branch made anew on it, without the member's commits
            self.git("server", "checkout", "-q", "--detach", "refs/remotes/origin/main")
            for name, text in {"code.txt": code, **files}.items():
                (self.server / name.replace("_", ".")).write_text(text)
            self.git("server", "add", ".")
            self.git("server", "commit", "-qm", "upstream (#9)")
            self.git("server", "update-ref", "refs/remotes/origin/main", "HEAD")
            sh(w, "git", "reset", "-q", "--hard", "refs/remotes/origin/main", env=self.env)
            sh(w, "git", "cherry-pick", x, env=self.env)
        refused = lambda: self.hd("ready", slug, ok=1)
        pick = lambda: sh(w, "git", "cherry-pick", second, env=self.env)
        for sha in (first, second):   # neither main nor the head holds them
            self.assertIn(sha[:7], refused())
        main("one\ntwo\nS\n", d_txt="1\n")
        self.assertNotIn(first[:7], refused())
        self.assertIn(second[:7], refused())
        pick()   # the first applied to this head conflicts
        self.hd("ready", slug)
        self.assertTrue(self.next(slug).startswith("check "), self.next(slug))
        main("one\ntwo\nthree\n")   # main took it back
        self.assertIn(first[:7], refused())
        (w / "code.txt").write_text("one\ntwo\nS, more\n")
        sh(w, "git", "commit", "-qa", "-C", second, env=self.env)
        self.assertIn(first[:7], refused())
        self.assertNotIn(second[:7], refused())

    def test_a_members_commit_whose_application_conflicts_is_lacking_though_git_leaves_the_heads_tree(self):
        slug, w = "pr-feat-x-server", self.d / "server/.worktrees/pr-feat-x-server"
        self.package()
        self.change("s", feature="feat/x", deps="x")
        self.git("server", "worktree", "add", "-q", "-b", "dev/s", ".worktrees/s", "fork/staging")
        binary = self.commit("s", code_txt="\0S\n")
        (self.d / "server/.worktrees/s/code.txt").unlink()
        deletion = self.commit("s")
        self.hd("ready", "s")
        self.judge("s")
        self.land("s")

        def lacks_both(on):   # git leaves the tree of `on` whole, and the head has neither
            for sha in (binary, deletion):
                r = subprocess.run(["git", "-C", self.server, "merge-tree", "--write-tree", f"--merge-base={sha}^", on, sha], capture_output=True, text=True)
                self.assertEqual((1, self.git("server", "rev-parse", f"{on}^{{tree}}")), (r.returncode, r.stdout.split("\n")[0]))
            refused = self.hd("ready", slug, ok=1)
            self.assertIn(binary[:7], refused)
            self.assertIn(deletion[:7], refused)
        x = self.git("server", "rev-parse", "feat/x")
        lacks_both(self.commit(slug, code_txt="\0the head's\n"))
        self.git("server", "checkout", "-q", "--detach", "refs/remotes/origin/main")
        (self.server / "code.txt").write_text("\0upstream's\n")
        self.git("server", "commit", "-qam", "upstream (#9)")
        self.git("server", "update-ref", "refs/remotes/origin/main", "HEAD")
        sh(w, "git", "reset", "-q", "--hard", "refs/remotes/origin/main", env=self.env)
        sh(w, "git", "cherry-pick", x, env=self.env)
        lacks_both("refs/remotes/origin/main")

    def test_a_package_waits_for_the_change_an_answer_names_until_it_lands(self):
        from unittest import mock

        import facts
        import hook
        slug = "pr-feat-x-server"
        self.package()
        self.commit(slug, b_txt="1\n")
        self.change("later", priority="P2")
        self.assertIn(f'Agent(dev, "hd show {slug} code")', self.next(slug))
        self.hd("ask", slug, "its number is main's now", "--option", "merge:wait:dep later", "--option", "now:go on", "--recommend", "merge")
        self.hd("answer", slug, "merge", "fine")
        self.assertFalse((self.d / "changes" / slug / "change.md").exists())
        self.assertIn(f"hand back `{slug}: filed later`", self.hd("answered", slug))
        with mock.patch.dict(os.environ, self.env), mock.patch.object(facts, "CONFIG", self.env["HD_CONFIG"]):
            self.assertEqual(hook.unrecorded({"change": slug}, f"{slug}: filed later"), "")
        self.assertRegex(self.next(slug), f"^wait {slug} .*dep later has not landed$")
        self.commit("later", l_txt="1\n")
        self.hd("ready", "later")
        self.judge("later")
        self.land("later")
        self.assertIn(f'Agent(dev, "hd show {slug} code")', self.next(slug))
        self.assertNotIn("hand back", self.hd("answered", slug))

    def test_a_member_amended_after_its_pick_is_dated_anew_and_its_package_lacks_it(self):
        self.package()
        slug, w = "pr-feat-x-server", self.d / "server/.worktrees/pr-feat-x-server"
        self.change("z", feature="feat/x", deps="x")
        self.git("server", "worktree", "add", "-q", "-b", "dev/z", ".worktrees/z", "fork/staging")
        dev = self.d / "server/.worktrees/z"
        first = self.commit("z", code_txt="one\ntwo\nZ\n")
        sh(w, "git", "cherry-pick", first, env=self.env)
        self.hd("ready", "z")   # the pick is of this very patch
        (dev / "code.txt").write_text("one\ntwo\nZ, amended\n")
        sh(dev, "git", "commit", "-qa", "--amend", "--no-edit", env=self.env)
        self.assertIn("date each anew", self.hd("ready", "z", ok=1))
        at = int(sh(dev, "git", "log", "-1", "--format=%at", env=self.env)) + 1   # now, were the clock not in the pick's second
        sh(dev, "git", "commit", "-q", "--amend", "--no-edit", f"--date={at} +0000", env=self.env)
        self.hd("ready", "z")
        self.judge("z")
        self.land("z")
        z = sh(dev, "git", "rev-parse", "HEAD", env=self.env)
        self.assertIn(f"lacks z ({z[:7]}", self.hd("ready", slug, ok=1))

    def test_nothing_is_written_before_the_approval_and_only_the_card_after(self):
        head = self.package()
        self.assertIn(f"card feat/x @{head[:7]} is ready to draw", self.next("feat/x"))
        card = self.hd("card", "feat/x")
        for text in ("push " + head[:7], "open draft PR feat/x", "## Summary", "ready for review", f"approve feat/x {head[:7]}"):
            self.assertIn(text, card)
        self.assertNotIn("comment", card)   # a new PR's body says it all
        self.hd("publish", "feat/x", ok=1)
        self.assertEqual(self.github()["writes"], [])
        self.hd("approve", "feat/x", "0" * 7, ok=1)
        self.hd("approve", "feat/x", head[:7])
        (self.d / "changes/pr-feat-x-server/pr-body.md").write_text("Changed after the yes.\n")
        self.assertIn("publish feat/x", self.next("feat/x"))
        self.assertIn("published: Up/server#7", self.hd("publish", "feat/x"))
        g = self.github()
        self.assertEqual([w[0] for w in g["writes"]], ["POST", "POST"])   # the PR, ready
        self.assertEqual((g["pr"]["draft"], g["comments"], g["pr"]["body"]), (False, [], "## Summary\nx\n"))
        self.assertEqual(sh(self.d / "server-fork.git", "git", "rev-parse", "feat/x", env=self.env), head)

    def test_a_stopped_publish_goes_on_from_its_next_step(self):
        import store
        head = self.package()
        self.hd("card", "feat/x")
        db = store.connect(str(self.d / "state/hd.db"))   # as a card was drawn when a new PR still got a comment
        steps, texts = (json.loads(x) for x in db.execute("SELECT steps_json, texts_json FROM card").fetchone())
        steps.insert(3, {**steps[3], "name": "comment", "findings": []})
        texts["pr-feat-x-server"]["comment"] = "Did x."
        db.execute("UPDATE card SET steps_json=?, texts_json=?", (json.dumps(steps), json.dumps(texts)))
        db.execute("UPDATE publish_step SET name='comment' WHERE n=4")
        db.execute("INSERT INTO publish_step(card, n, name) VALUES (1, 5, 'ready')")
        db.close()
        self.hd("approve", "feat/x", head[:7])
        (self.d / "github.json").write_text(json.dumps({"pr": None, "comments": [], "writes": [], "check": "failure"}))
        self.assertRegex(self.hd("publish", "feat/x", ok=1), "CI at .* failed: build; steps left: ci, comment, ready")
        g = self.github()
        self.assertEqual(len(g["writes"]), 1)
        g["check"] = "success"
        (self.d / "github.json").write_text(json.dumps(g))
        self.assertIn("published", self.hd("publish", "feat/x"))
        self.assertEqual([w[0] for w in self.github()["writes"]], ["POST", "POST"])   # the PR was opened once
        self.assertEqual(self.github()["comments"], [])

    def test_an_upstream_with_no_checks_is_not_waited_for_and_a_pr_marked_ready_by_hand_is_done(self):
        head = self.package()
        world = {"pr": None, "comments": [], "writes": [], "check": None, "releases": []}
        put = lambda g: (self.d / "github.json").write_text(json.dumps(g))
        put(world | {"workflows": [{"state": "active"}]})
        self.assertIn(f"CI at {head[:7]}", self.hd("card", "feat/x"))
        put(world | {"workflows": [{"state": "disabled_manually"}]})
        card = self.hd("card", "feat/x")
        self.assertIn("no CI to wait for", card)
        self.assertNotIn("CI at", card)
        self.hd("approve", "feat/x", head[:7])
        put(world)   # the workflows are not answered: unknown, never none
        self.assertIn("stopped: GitHub did not answer the workflows read (HTTP 404 {})", self.publish(ok=75))
        g = self.github()
        self.assertTrue(g["pr"]["draft"])
        g["pr"]["draft"] = False   # by the user's hand
        put(g | {"workflows": []})
        said = self.hd("publish", "feat/x")
        self.assertIn("no checks to wait for: Up/server has no active workflow", said)
        self.assertIn("published: Up/server#7", said)
        self.assertEqual([w[:2] for w in self.github()["writes"]], [["POST", "pulls"]])   # opened once, and no write to mark it

    def test_an_upstream_with_no_checks_has_its_draft_marked_ready(self):
        head = self.package()
        (self.d / "github.json").write_text(json.dumps({"pr": None, "comments": [], "writes": [], "check": None, "workflows": [], "releases": []}))
        self.hd("card", "feat/x")
        self.hd("approve", "feat/x", head[:7])
        self.assertIn("published: Up/server#7", self.hd("publish", "feat/x"))
        self.assertFalse(self.github()["pr"]["draft"])

    def test_a_read_without_an_answer_is_asked_again_and_the_exit_says_whether_a_step_is_left(self):
        head = self.package()
        self.hd("card", "feat/x")
        self.hd("approve", "feat/x", head[:7])
        self.publish()
        answers = lambda **parts: (self.d / "unanswered").write_text(json.dumps({k.replace("_", "-"): v for k, v in parts.items()}))
        unknown = [422, {"message": "No commit found for SHA: x"}]
        for n, (why, reads) in enumerate({"no response": [[0, ""]], "a server's fault": [[502, "bad gateway"]], "a head upstream holds later": [unknown] * 7}.items(), 1):
            with self.subTest(why):
                g = self.github()
                (self.d / "github.json").write_text(json.dumps(g | {"workflows": [{"state": "active"}]}))
                self.push_again(n)
                answers(check_runs=reads)
                said = self.publish()
                self.assertIn("published: Up/server#7", said)
                self.assertEqual(said.count("waited"), len(reads))
                self.assertEqual([c["body"] for c in self.github()["comments"]], [f"Did {i}." for i in range(1, n + 1)])
        self.push_again(9)
        answers(check_runs=[[403, {"message": "rate limit"}]] * 5)
        self.assertRegex(self.publish(ok=75), r"stopped: GitHub did not answer the CI read \(HTTP 403 .*rate limit.*\); steps left: ci, comment: run it again")
        self.assertEqual(len(self.github()["comments"]), 3)
        answers(comments=[[0, ""]] * 5)
        self.assertIn("comments read (no response); steps left: comment: run it again", self.publish(ok=75))
        self.assertIn("published", self.publish())   # the approval was kept
        self.assertEqual(self.github()["comments"][-1]["body"], "Did 9.")

    def push_again(self, n):
        """A new head of the open PR, its card approved."""
        slug = "pr-feat-x-server"
        head = self.commit(slug, b_txt=f"{n}\n")
        (self.d / "changes" / slug / "pr-comment.md").write_text(f"Did {n}.\n")
        self.hd("ready", slug)
        self.land(slug, "--check")
        self.judge(slug)
        self.hd("card", "feat/x")
        self.hd("approve", "feat/x", head[:7])

    def test_checks_are_waited_for_where_a_workflow_or_a_check_is(self):
        from types import SimpleNamespace
        from unittest import mock

        import publish
        run = lambda status, conclusion=None: [{"id": 5, "name": "build", "status": status, "conclusion": conclusion}]
        for why, active, shown in (("a workflow whose run has not shown yet", True, [[], [], run("completed", "success")]),
                                   ("no workflow, and a check of another's at the head", False, [run("in_progress"), run("completed", "success")])):
            with self.subTest(why), mock.patch.object(publish, "wait") as wait, mock.patch.object(publish, "checks", side_effect=shown), \
                    mock.patch.object(publish, "gh", return_value={"workflows": [{"state": "active"}] * active}):
                self.assertEqual(publish.ci("0" * 40, SimpleNamespace(upstream="Up/server", format=""))["checks"], ["build"])
                self.assertEqual(wait.call_count, len(shown) - 1)

    def test_a_check_red_by_mains_move_alone_does_not_stop_the_publish_and_any_other_red_does(self):
        # the formatter of this world: a file that holds "loose" is not formatted
        (self.d / "format").write_text("""#!/bin/sh
[ -e "$SANDBOX/no-format" ] && { echo "could not run: no java"; exit 75; }
c=$1; shift 2; export GIT_INDEX_FILE=$SANDBOX/format-index; git read-tree "$c"
for f; do b=$(git show "$c:$f" | sed s/loose/tight/ | git hash-object -w --stdin); git update-index --cacheinfo "100644,$b,$f"; done
git write-tree
""")
        self.write_config(format=f"sh {self.d}/format")
        up = self.d / "up"
        sh(self.d, "git", "clone", "-q", "server-up.git", "up", env=self.env)

        def main_moves(**files):
            for n, text in files.items():
                (up / n.replace("_", ".")).write_text(text)
            sh(up, "git", "add", ".", env=self.env)
            sh(up, "git", "commit", "-qm", "main moves", env=self.env)
            sh(up, "git", "push", "-q", "origin", "HEAD:main", env=self.env)
        main_moves(old_kt="loose\n", still_kt="loose\n")
        head = self.package()
        self.assertIn("red only for files that main changed while it ran", self.hd("card", "feat/x"))
        self.hd("approve", "feat/x", head[:7])

        def merge(own="1\n"):   # what GitHub made of the head and main, and the job checks out
            sh(up, "git", "fetch", "-q", self.server, head, env=self.env)
            sh(up, "git", "checkout", "-q", "--detach", base, env=self.env)
            sh(up, "git", "merge", "-q", "--no-ff", "--no-commit", head, env=self.env)
            (up / "a.txt").write_text(own)
            sh(up, "git", "add", ".", env=self.env)
            sh(up, "git", "commit", "-qm", "merge", env=self.env)
            at = sh(up, "git", "rev-parse", "HEAD", env=self.env)
            sh(up, "git", "push", "-q", "-f", "origin", "HEAD:refs/pull/7/merge", env=self.env)
            sh(up, "git", "checkout", "-q", "main", env=self.env)
            return at
        base = sh(up, "git", "rev-parse", "HEAD", env=self.env)
        clean, loose = merge(), merge("loose\n")
        sh(up, "git", "push", "-q", "origin", f"{clean}:refs/pull/8/merge", env=self.env)
        main_moves(old_kt="tight\n")
        note = lambda path, message="Not formatted. Run it.": {"annotation_level": "failure", "path": path, "message": message}
        exit1 = note(".github", "Process completed with exit code 1.")

        def publishes(at, *notes, log=True, ok=1):
            g = self.github() if (self.d / "github.json").exists() else {"pr": None, "comments": [], "writes": []}
            g.pop("log", None)
            g |= {"check": "failure", "annotations": [exit1, *notes]} | ({"log": f"fetch origin +{at}:refs/remotes/pull/7/merge\n"} if log else {})
            (self.d / "github.json").write_text(json.dumps(g))
            return self.hd("publish", "feat/x", ok=ok)
        old = note("old.kt")
        for why, said in {
            "names no file": publishes(clean),
            "GitHub did not give what it said": publishes(clean, old, log=False),
            "the package's: a.txt": publishes(clean, old, note("a.txt")),
            "as main had them": publishes(clean, old, note("still.kt")),
            "red: build: failure\n": publishes(clean, note("old.kt", "error: cannot find symbol")),
            "and the package's: a.txt": publishes(loose, old),   # past the names GitHub kept
        }.items():
            with self.subTest(why):
                self.assertIn("red: build: failure" if why == "names no file" else why, said)
                self.assertRegex(said, "stopped: CI at .* failed: build")
        (self.d / "no-format").write_text("")
        said = publishes(clean, old)
        self.assertIn("could not be read: could not run: no java", said)
        self.assertIn("stopped", said)
        (self.d / "no-format").unlink()
        self.assertEqual(len(self.github()["writes"]), 1)   # the PR, and nothing since
        said = publishes(clean, old, ok=0)
        self.assertIn(f"red: build: not the package's: it checked {clean[:9]}", said)
        self.assertIn("(old.kt)", said)
        self.assertIn("published", said)
        self.assertEqual([w[1] for w in self.github()["writes"]][1:], ["graphql"])   # ready, and no other act

    def test_a_refused_write_spends_the_approval(self):
        head = self.package()
        self.hd("card", "feat/x")
        self.hd("approve", "feat/x", head[:7])
        (self.d / "refuse").write_text("")
        self.assertIn("refused", self.hd("publish", "feat/x", ok=1))
        self.assertIn("no approved card", self.hd("publish", "feat/x", ok=1))
        self.assertIn("the last publish was refused", self.hd("card", "feat/x"))

    def release(self, tag="243.3-v2") -> str:
        """A landed client change whose feature is the release; its replay does as the file `plays` says, and records what it played."""
        play = f'f() {{ . {self.d}/plays; sha256sum code.txt | cut -d" " -f1 >> {self.d}/state/stack/release-replayed; }}; f'
        self.cfg["repos"]["client"]["replay"] = play
        (self.d / "hd.yaml").write_text(json.dumps(self.cfg))
        (self.d / "state/stack").mkdir(parents=True, exist_ok=True)
        (self.d / "plays").write_text("")
        self.git("client", "tag", "v0.1")   # the last release
        self.git("client", "push", "-q", "origin", "v0.1")
        self.lands("v", feature=f"release/{tag}")
        return f"pr-release-{tag}-client"

    def lands(self, slug, **kw):
        self.change(slug, "client", **kw)
        self.commit(slug, repo="client", **{f"{slug}_txt": "1\n"})
        self.hd("ready", slug)
        self.judge(slug)
        self.land(slug)

    def test_a_landed_change_that_names_a_release_leads_to_its_card_with_no_dev_run(self):
        slug = self.release()
        kept = self.d / "evidence" / slug / "assets"
        self.assertTrue(self.next(slug).startswith("check"), self.next(slug))
        self.assertIn("not passed yet", self.hd("card", "release/243.3-v2", ok=1))
        self.land(slug, "--check")
        head = self.live("client")
        self.assertEqual(self.git("client", "rev-parse", "release/243.3-v2"), head)
        self.assertEqual(sorted(x.name for x in kept.iterdir()), ["app-243.3-v2.apk", "notices.md"])
        notes = (self.d / "changes" / slug / "release-notes.md").read_text()
        self.assertTrue(notes.startswith("# RuneLight 243.3-v2\n"), notes)
        self.assertIn("build 243.3, repacked with RuneLight. It needs an [OpenRune server of revision 243]", notes)
        self.assertIn("/blob/243.3-v2/docs/offsets.md)).\n- feat: v\n\n", notes)
        self.assertIn('Agent(qa, "hd show', self.next(slug))   # its notes are read
        self.judge(slug, rows=[{"id": "notes", "ok": True, "note": ""}])
        self.assertIn("is ready to draw: hd card release/243.3-v2", self.hd())
        (kept / "offsets.md").write_text("attached no more")
        card = self.hd("card", "release/243.3-v2")
        self.assertNotIn("offsets.md   sha256", card)
        for text in ("Up/client release 243.3-v2", f"tag 243.3-v2 at {head[:7]}", "── title ──  RuneLight 243.3-v2\n", "server of revision 243", "attach app-243.3-v2.apk   sha256 ", "attach notices.md"):
            self.assertIn(text, card)
        self.assertFalse((self.d / "github.json").exists() and self.github()["writes"])   # nothing went out by itself
        self.assertEqual(self.git("client", "ls-remote", "--tags", "origin", "243.3-v2"), "")
        self.lands("later")   # what lands meanwhile is of the next one
        self.assertIn("waits for the user: hd card release/243.3-v2", self.hd())
        self.hd("approve", "release/243.3-v2", head[:7])
        apk = kept / "app-243.3-v2.apk"
        built = apk.read_text()
        apk.write_text("another build")
        self.assertIn("is not the file the card named", self.hd("publish", "release/243.3-v2", ok=1))
        self.assertEqual(self.github()["releases"][-1]["draft"], True)   # nothing was released
        self.assertIn("has not passed the release replay", self.hd("card", "release/243.3-v2", ok=1))
        apk.write_text(built)
        self.hd("card", "release/243.3-v2")
        self.hd("approve", "release/243.3-v2", head[:7])
        self.assertIn("published", self.hd("publish", "release/243.3-v2"))
        self.assertEqual(sh(self.d / "client-up.git", "git", "rev-parse", "243.3-v2", env=self.env), head)
        self.assertEqual((self.d / "uploads").read_text(), "243.3-v2 app-243.3-v2.apk Up/client\n243.3-v2 notices.md Up/client\n")
        self.assertEqual(self.github()["releases"][-1]["draft"], False)
        self.assertEqual([w[1] for w in self.github()["writes"]], ["releases", "releases/1"])   # one draft, though two publishes
        self.assertIn("no comment 900 on an open package's PR", self.hd("triage", "900", "ack", ok=1))   # a release is no PR, and is passed over
        shutil.rmtree(kept)   # released: nothing of it is due, whatever goes
        self.assertEqual(self.next(slug), "")

    def test_the_client_is_released_as_runelight_with_its_documents_linked_at_the_tag(self):
        text = (ROOT / "tracks/client/release-notes.md").read_text()
        names = yaml.safe_load((ROOT / "hd.yaml").read_text())["repos"]["client"]["releases"]
        self.assertTrue(text.startswith("# RuneLight {tag}\n"))
        self.assertEqual(names, {"build/check/client.apk": "RuneLight-{tag}.apk", "THIRD_PARTY_NOTICES.md": "THIRD_PARTY_NOTICES.md"})
        for name in ("android-protocol.md", "offsets.md"):
            self.assertIn(f"(https://github.com/AlexPerrin/RuneLight/blob/{{tag}}/docs/{name})", text)

    def test_a_refused_release_lists_a_dev_and_a_member_that_lands_makes_it_again(self):
        slug = self.release()
        (self.d / "plays").write_text('echo "FAIL client/restart FAILED -> the app must start again"; exit 1')
        self.assertIn("FAIL client/restart", self.land(slug, "--check", ok=1))
        self.assertIn("client/restart", self.next(slug))
        self.assertIn('Agent(dev, "hd show', self.next(slug))
        self.assertFalse((self.d / "evidence" / slug).exists())
        old = self.live("client")
        self.hd("new", "fix", "--track", "client", "--title", "fix: it starts again", "--blocks", slug)
        self.assertIn("members not landed: fix", self.next(slug))
        self.agree("fix", [{"id": "judged", "text": "x", "source": "y", "judged": "z"}])
        self.commit("fix", repo="client", fix_txt="1\n")
        self.hd("ready", "fix")
        self.judge("fix")
        (self.d / "plays").write_text("")
        self.land("fix")
        self.assertTrue(self.next(slug).startswith("check"), self.next(slug))
        self.land(slug, "--check")
        self.assertNotEqual(self.live("client"), old)
        self.assertEqual(self.git("client", "rev-parse", "release/243.3-v2"), self.live("client"))
        self.assertIn("- feat: v\n- fix: it starts again\n", (self.d / "changes" / slug / "release-notes.md").read_text())

    def ports(self, *builds):
        """Client changes that take the client back to older official builds than live's 243.3, each on the release of the one before it."""
        self.cfg["repos"]["client"]["build"] = 'git show "$HD_LIVE:build.txt" 2>/dev/null || echo 243.3'
        self.release("243.3-v2")
        before = []
        for b in builds:
            self.change(f"port-{b}", "client", criteria=[{"id": "scope", "text": "x", "source": "y", "paths": ["build.txt"]}], feature=f"release/{b}-v1", **({"deps": before} if before else {}))
            before = [f"port-{b}"]

    def ported(self, build, commit=True) -> str:
        """The port's release, made and judged."""
        if commit:
            self.commit(f"port-{build}", repo="client", build_txt=f"{build}\n")
        self.hd("ready", f"port-{build}")
        self.land(f"port-{build}", "--check")
        slug = f"pr-release-{build}-v1-client"
        self.land(slug, "--check")
        self.judge(slug, rows=[{"id": "notes", "ok": True, "note": ""}])
        return (self.d / "changes" / slug / "release-notes.md").read_text()

    def test_a_port_to_an_older_build_never_lands_whatever_its_state(self):
        self.ports("242.3")
        self.change("other", "client")
        live = self.live("client")

        def refused():
            self.assertNotIn("port-242.3", "\n".join(x for x in self.hd().splitlines() if x.startswith("land ")))
            self.assertIn("never lands", self.land("port-242.3", ok=1))
            self.assertIn("never lands", self.land("port-242.3", "other", ok=1))
            self.assertEqual(self.live("client"), live)
        head = self.commit("port-242.3", repo="client", build_txt="242.3\n")
        refused()
        self.hd("ready", "port-242.3")
        self.assertTrue(self.next("port-242.3").startswith("check"), self.next("port-242.3"))
        refused()
        self.land("port-242.3", "--check")
        self.assertEqual(self.next("port-242.3"), "")
        refused()
        self.land("pr-release-242.3-v1-client", "--check")
        refused()
        # nor by another way: a ref, or a change that holds its commit
        self.assertIn("release/older", self.land("--from", "client/port-242.3", "--repo", "client", ok=1))
        self.git("client", "worktree", "add", "-q", "-b", "client/other", ".worktrees/other", head)
        self.commit("other", repo="client", other_txt="1\n")
        self.hd("ready", "other")
        self.judge("other")
        self.assertIn("release/older", self.land("other", ok=1))
        self.assertEqual(self.live("client"), live)

    def test_a_landed_port_stays_landed_when_live_moves_to_a_newer_build(self):
        self.ports()
        self.lands("newer", feature="release/243.4-v1")
        self.commit("newest", repo="client", build_txt="243.4\n")
        self.change("newest", "client")
        self.hd("ready", "newest")
        self.judge("newest")
        self.land("newest")
        self.assertEqual(self.at_live("build.txt", "client"), "243.4")
        self.assertEqual(self.next("v"), "")
        slug = "pr-release-243.3-v2-client"
        self.assertIn("made of live", self.next(slug))   # never a port's: what it is made of landed
        self.land("--revert", "newest")   # what puts live back on the build before is no port
        self.land(slug, "--check")

    def test_a_ports_release_is_made_of_its_head_and_a_refusal_is_the_ports(self):
        self.ports("242.3", "242.4")
        self.assertIn("members not landed: port-242.3", self.next("pr-release-242.3-v1-client"))
        self.assertIn("waits for port-242.3", self.land("pr-release-242.3-v1-client", "--check", ok=1))
        self.assertIn("dep port-242.3 has not passed its judge", self.next("port-242.4"))
        self.commit("port-242.3", repo="client", build_txt="242.3\n", stray_txt="1\n")
        self.assertIn("scope/path", self.land("port-242.3", "--check", ok=1))
        w = self.client / ".worktrees/port-242.3"
        sh(w, "git", "reset", "-q", "--hard", "HEAD^", env=self.env)
        head = self.commit("port-242.3", repo="client", build_txt="242.3\n")
        self.hd("ready", "port-242.3")
        self.land("port-242.3", "--check")
        slug = "pr-release-242.3-v1-client"
        self.assertIn("made of port-242.3", self.next(slug))
        (self.d / "plays").write_text('echo "FAIL client/restart FAILED -> the app must start again"; exit 1')
        self.assertIn("FAIL client/restart", self.land(slug, "--check", ok=1))
        self.assertIn('Agent(dev, "hd show port-242.3 code")', self.next("port-242.3"))
        self.assertTrue(self.next(slug).startswith("wait"), self.next(slug))
        (self.d / "plays").write_text("")
        sh(w, "git", "commit", "-q", "--amend", "--date=now", "-m", "again", env=self.env)
        fixed = self.git("client", "rev-parse", "client/port-242.3")
        self.assertNotEqual(fixed, head)
        live, notes = self.live("client"), self.ported("242.3", commit=False)
        self.assertIn("build 242.3, repacked with RuneLight. It needs an [OpenRune server of revision 242]", notes)
        self.assertIn("\n- feat: v\n\n", notes)
        self.assertEqual((self.git("client", "rev-parse", "release/242.3-v1"), self.live("client")), (fixed, live))
        self.assertIn(f"tag 242.3-v1 at {fixed[:7]}", self.hd("card", "release/242.3-v1"))
        self.assertFalse((self.d / "github.json").exists() and self.github()["writes"])

    def test_older_releases_are_made_one_on_the_other_and_published_in_order(self):
        self.ports("242.3", "242.4")
        (self.d / "github.json").write_text(json.dumps({"pr": None, "comments": [], "writes": [], "check": None, "releases": [{"id": 9, "tag_name": "243.3-v1", "draft": False, "published_at": "then"}]}))
        self.ported("242.3")
        self.assertIn('Agent(dev, "hd show port-242.4 code")', self.next("port-242.4"))   # its dep is met, and nothing is published
        notes = self.ported("242.4")
        self.assertIn("build 242.4, ", notes)
        self.assertNotIn("feat: v", notes)   # that is of the release before it
        self.land("pr-release-243.3-v2-client", "--check")
        notes = (self.d / "changes/pr-release-243.3-v2-client/release-notes.md").read_text()
        self.assertIn("build 243.3, ", notes)
        self.assertNotIn("feat: v", notes)
        for b in ("242.3", "242.4"):
            self.hd("card", f"release/{b}-v1")
            self.hd("approve", f"release/{b}-v1", self.git("client", "rev-parse", "--short=7", f"release/{b}-v1"))
        self.assertIn("242.3-v1 comes first", self.hd("publish", "release/242.4-v1", ok=1))
        self.assertEqual(self.github()["writes"], [])
        self.hd("publish", "release/242.3-v1")
        self.hd("publish", "release/242.4-v1")
        self.assertEqual([w[-1]["make_latest"] for w in self.github()["writes"] if w[0] == "PATCH"], ["false", "false"])   # 243.3-v1 is out
        self.assertEqual(self.git("client", "rev-parse", "242.4-v1"), self.git("client", "rev-parse", "client/port-242.4"))
        self.assertEqual(self.next("port-242.3"), "")
        said = subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, {str(ROOT / 'stack')!r}); import sweep; print(*sweep.worktrees([]), sep='\\n')"], env=self.env, capture_output=True, text=True).stdout
        self.assertIn("port-242.3: its change is landed or closed", said)   # released, it is over
        self.assertFalse((self.client / ".worktrees/port-242.4").exists())

    def test_a_release_killed_at_its_replay_is_made_by_the_next_run(self):
        slug = self.release()
        (self.d / "plays").write_text("kill -9 $PPID; exit 1")
        self.land(slug, "--check", ok=-9)
        self.assertTrue(self.next(slug).startswith("check"), self.next(slug))
        (self.d / "plays").write_text("")
        self.land(slug, "--check")
        self.assertIn('Agent(qa, "hd show', self.next(slug))

    def test_a_release_is_the_next_of_its_build_and_of_the_build_live_is(self):
        self.assertIn("the next release of build 243.3 is 243.3-v2", self.land(self.release("243.3-v3"), "--check", ok=1))
        self.lands("w", feature="release/0.2")
        self.assertIn("a release's is release/<OSRS build>-v<n>", self.land("pr-release-0.2-client", "--check", ok=1))
        self.lands("x", feature="release/243.4-v1")
        self.assertIn("is of the official build 243.3, and the release is 243.4-v1", self.land("pr-release-243.4-v1-client", "--check", ok=1))

    def published(self):
        """feat/x with its PR #7 open and out of draft."""
        head = self.package()
        self.hd("card", "feat/x")
        self.hd("approve", "feat/x", head[:7])
        self.hd("publish", "feat/x")

    def pr(self, name, number=8, **kw):
        """The PR of a feature that replaces another, as GitHub has it."""
        g = self.github()
        g.setdefault("parts", {})[f"feat/{name}"] = {"number": number, "state": "open", "draft": False, "title": f"feat: part {name}", "body": "", "node_id": "N",
                                                     "head": {"sha": "0" * 40}, "merged_at": None, "merge_commit_sha": None, **kw}
        (self.d / "github.json").write_text(json.dumps(g))

    def first(self):
        """feat/x replaced by feat/y, whose PR is open, and feat/z, which builds on it and has neither PR nor text."""
        self.published()
        self.part("y")
        self.change("z", feature="feat/z", deps="y")
        self.hd("replaced", "feat/x", "feat/y", "feat/z")
        self.pr("y")

    def part(self, name):
        """A feature that replaces another: landed, its package passed."""
        self.change(name, feature=f"feat/{name}")
        self.commit(name, **{f"{name}_txt": "1\n"})
        self.hd("ready", name)
        self.judge(name)
        self.land(name)
        slug = f"pr-feat-{name}-server"
        d = self.d / "changes" / slug
        d.mkdir(parents=True)
        (d / "criteria.json").write_text('[{"id": "judged", "text": "claims hold", "source": "upstream"}]')
        (d / "pr-title.txt").write_text(f"feat: part {name}\n")
        self.commit(slug, branch=f"feat/{name}", **{f"{name}_txt": "1\n"})
        self.hd("ready", slug)
        self.land(slug, "--check")
        self.judge(slug)

    COMMENT = "Closing this PR, replaced by:\n\n- feat: part y (#8)\n- feat: z"

    def closing(self) -> str:
        """The closing card drawn: what an approval of it names."""
        return self.hd("card", "feat/x").split("@")[1][:7]

    def test_a_replaced_feature_waits_for_the_pr_of_its_first_part_then_comments_and_closes(self):
        self.published()
        self.part("y")
        self.change("z", feature="feat/z", deps="y")
        writes = len(self.github()["writes"])
        self.hd("replaced", "feat/x", "feat/y", "feat/z")

        def waits(why="no open PR yet of feat/y"):
            self.assertTrue(self.next("pr-feat-x-server").rstrip().endswith(why), self.next("pr-feat-x-server"))
            self.assertEqual(self.next("feat/x"), "")
            self.hd("card", "feat/x", ok=1)
        self.assertIn("is ready to draw: hd card feat/y", self.hd())
        waits()
        self.hd("approve", "feat/y", self.hd("card", "feat/y").split("@")[1][:7])
        self.assertIn("steps left: hd publish feat/y", self.hd())
        waits()
        self.pr("y", state="closed")
        waits()
        gh = (self.d / "bin/gh").read_text()
        (self.d / "bin/gh").write_text("#!/bin/sh\nexit 1\n")
        waits("the PR of feat/y: GitHub did not answer")
        (self.d / "bin/gh").write_text(gh)
        self.pr("y", state="closed", merged_at="then")
        self.assertIn("is ready to draw", self.next("feat/x"))
        self.pr("y")
        self.assertIn("is ready to draw", self.next("feat/x"))
        card = self.hd("card", "feat/x")
        self.assertIn(f"1 Up/server: comment   ── text ──\n{self.COMMENT}\n  2 Up/server: close the PR\n  yes:", card)
        self.assertIn("Up/server#7", card)
        self.hd("publish", "feat/x", ok=1)
        self.assertEqual(len(self.github()["writes"]), writes)
        self.hd("approve", "feat/x", self.closing())
        self.assertIn("published: Up/server#7", self.hd("publish", "feat/x"))
        self.assertEqual(self.github()["writes"][writes:], [["POST", "issues/7/comments", {"body": self.COMMENT}], ["PATCH", "pulls/7", {"state": "closed"}]])
        self.assertEqual(self.next("feat/x"), "")
        self.assertIn("no open PR left", self.hd("card", "feat/x", ok=1))

    def test_a_close_killed_around_either_write_goes_on_with_one_comment(self):
        self.first()
        kept = (self.d / "github.json").read_text()
        for when in ("before POST", "after POST", "before PATCH", "after PATCH"):
            with self.subTest(when):
                (self.d / "github.json").write_text(kept)
                self.hd("replaced", "feat/x", "feat/y", "feat/z")
                import store
                db = store.connect(str(self.d / "state/hd.db"))
                db.execute("DELETE FROM approval WHERE card > 1")
                db.execute("DELETE FROM publish_step WHERE card > 1")
                db.execute("DELETE FROM card WHERE id > 1")
                db.close()
                self.hd("approve", "feat/x", self.closing())
                (self.d / "kill").write_text(when)
                self.hd("publish", "feat/x", ok=-9)
                self.assertIn("publish feat/x", self.next("feat/x"))
                self.assertIn("published", self.hd("publish", "feat/x"))
                g = self.github()
                self.assertEqual(([c["body"] for c in g["comments"]], g["pr"]["state"]), ([self.COMMENT], "closed"))

    def test_a_refused_close_is_drawn_again_and_its_comment_is_not_posted_twice(self):
        self.first()
        self.hd("approve", "feat/x", self.closing())
        (self.d / "kill").write_text("before PATCH")
        self.hd("publish", "feat/x", ok=-9)
        (self.d / "refuse").write_text("")
        self.assertIn("refused", self.hd("publish", "feat/x", ok=1))
        (self.d / "refuse").unlink()
        self.assertIn("the last publish was refused", self.hd("card", "feat/x"))
        self.hd("approve", "feat/x", self.closing())
        self.assertIn("published", self.hd("publish", "feat/x"))
        self.assertEqual([c["body"] for c in self.github()["comments"]], [self.COMMENT])

    def test_marking_a_feature_replaced_voids_what_was_approved_and_refuses_a_circle(self):
        head = self.package()
        self.hd("card", "feat/x")
        self.hd("approve", "feat/x", head[:7])
        self.part("y")
        self.hd("replaced", "feat/x", "feat/none", ok=1)
        self.hd("replaced", "feat/x", "feat/x", ok=1)
        self.hd("replaced", "feat/x", "feat/y")
        self.hd("replaced", "feat/y", "feat/x", ok=1)
        self.hd("publish", "feat/x", ok=1)
        self.assertEqual(self.next("feat/x"), "")   # it has no PR to close
        self.hd("replaced", "feat/x")
        self.assertIn("is ready to draw", self.next("feat/x"))

    def test_a_replacement_names_a_part_by_its_pr_only_where_that_is_open(self):
        import types
        from unittest import mock

        import publish
        part = lambda f, up="Up/server", text="feat: {}\n": types.SimpleNamespace(feature=f, title=f"feat: the members of {f}", repo=types.SimpleNamespace(upstream=up), read=lambda n: text.format(f))
        prs = {"a": {"number": 8, "state": "open", "merged_at": None, "title": "feat: a, live"}, "b": {}, "c": {"number": 9, "state": "closed", "merged_at": None, "title": "old"},
               "d": {"number": 3, "state": "closed", "merged_at": "then", "title": "feat: d"}, "e": None}
        with mock.patch.object(publish, "pr_of", lambda p: prs[p.feature]):
            self.assertEqual(publish.replacement(part("x"), [part("a"), part("b"), part("c", text=""), part("d", "Up/central")]).splitlines()[2:],
                             ["- feat: a, live (#8)", "- feat: b", "- feat: the members of c", "- feat: d (Up/central#3)"])
            self.assertIsNone(publish.replacement(part("x"), [part("e")]))

    def builds(self):
        """feat/x published as #7, and y of feat/y, which builds on x, landed."""
        self.published()
        self.change("y", feature="feat/y", deps="x")
        self.assertIn('Agent(dev, "hd show y code")', self.next("y"))   # the member itself waits for no PR
        self.commit("y", b_txt="1\n")
        self.hd("ready", "y")
        self.judge("y")
        self.land("y")

    def x_is(self, **kw):
        """#7 as GitHub has it now."""
        g = self.github()
        g["pr"].update(kw)
        (self.d / "github.json").write_text(json.dumps(g))

    def merges(self):
        """Upstream main with feat/x in it, as a squash and as a merge, each its commit; this clone has not fetched it."""
        main = self.git("server", "rev-parse", "refs/remotes/origin/main")
        for how in (["--squash"], ["--no-ff", "-m", "Merge feat/x"]):
            self.git("server", "checkout", "-q", "--detach", main)
            self.git("server", "merge", "-q", *how, "feat/x")
            if how == ["--squash"]:
                self.git("server", "commit", "-qm", "feat: x (#7)")
            self.git("server", "update-ref", "refs/remotes/origin/main", main)
            yield self.git("server", "rev-parse", "HEAD")

    def test_a_package_waits_until_the_pr_it_builds_on_is_open_at_its_packages_head_or_merged(self):
        self.builds()
        slug, built = "pr-feat-y-server", 'Agent(dev, "hd show pr-feat-y-server code")'
        waits = lambda why: self.assertIn(f"wait {slug} server P2 runs 0 members build on feat/x: {why}", self.next(slug))
        head = self.git("server", "rev-parse", "feat/x")
        self.assertIn(built, self.next(slug))   # open at the head its package has
        shown = self.hd("show", slug)
        self.assertIn(f"branch feat/y (from {head})", shown)
        self.assertIn("depends on: #7. Its publish opens its body", shown)
        kept = (self.d / "github.json").read_text()
        (self.d / "github.json").unlink()
        waits("it has no open PR")
        (self.d / "github.json").write_text(kept)
        self.x_is(state="closed")
        waits("it has no open PR")
        self.x_is(state="open")
        moved = self.commit("pr-feat-x-server", c_txt="1\n")
        waits(f"its PR #7 is at {head[:7]}, its package at {moved[:7]}")
        self.x_is(head={"sha": moved})
        self.assertIn(built, self.next(slug))
        for merge in self.merges():
            self.x_is(state="closed", merged_at="then", merge_commit_sha=merge)
            waits("its PR #7 is merged, and refs/remotes/origin/main was not fetched since")
            self.assertIn("branch feat/y (from refs/remotes/origin/main)", self.hd("show", slug))
            self.git("server", "update-ref", "refs/remotes/origin/main", merge)
            self.assertIn(built, self.next(slug))
        (self.d / "bin/gh").write_text("#!/bin/sh\nexit 1\n")
        waits("GitHub did not answer")

    def test_a_package_holds_the_head_it_builds_on_and_only_the_rest_is_its_own(self):
        self.builds()
        self.write_config(alone='echo "$HD_BASE" > "$SANDBOX/base"; ./check --base "$HD_BASE"')
        slug, w = "pr-feat-y-server", self.d / "server/.worktrees/pr-feat-y-server"
        on, told = self.git("server", "rev-parse", "feat/x"), lambda: (self.d / "base").read_text().strip()
        d = self.d / "changes" / slug
        d.mkdir(parents=True)
        (d / "criteria.json").write_text('[{"id": "judged", "text": "claims hold", "source": "upstream"}]')
        (d / "pr-title.txt").write_text("feat: y\n")

        def passes():
            self.hd("ready", slug)
            self.assertTrue(self.next(slug).startswith("check "), self.next(slug))
            self.land(slug, "--check")
            self.judge(slug)
            self.assertIn("1 commit and 1 file of its own", self.hd("card", "feat/y"))

        def lacks(commit):
            self.assertIn(f'Agent(dev, "hd show {slug} code")', self.next(slug))
            for said in (self.next(slug), self.hd("ready", slug, ok=1), self.hd("card", "feat/y", ok=1)):
                self.assertIn(f"lacks feat/x at {commit[:9]}", said)
        self.commit(slug, branch="feat/y", b_txt="1\n")   # from upstream main: x is not in it
        self.assertIn("lacks feat/x at", self.hd("ready", slug, ok=1))
        sh(w, "git", "reset", "-q", "--hard", on, env=self.env)
        self.commit(slug, b_txt="1\n")
        (d / "pr-body.md").write_text("## Summary\ny\n")
        passes()
        self.assertEqual(told(), on)
        moved = self.commit("pr-feat-x-server", c_txt="1\n")
        self.assertIn("its PR #7 is at", self.next(slug))
        sh(w, "git", "merge", "-q", "--no-edit", "feat/x", env=self.env)   # before #7 shows it: nothing of it goes out
        self.assertIn("its PR #7 is at", self.hd("card", "feat/y", ok=1))
        self.assertIn("its PR #7 is at", self.hd("approve", "feat/y", "0", ok=1))
        sh(w, "git", "reset", "-q", "--hard", "HEAD~1", env=self.env)
        self.x_is(head={"sha": moved})
        lacks(moved)
        sh(w, "git", "merge", "-q", "--no-edit", "feat/x", env=self.env)
        passes()
        self.assertEqual(told(), moved)
        before = sh(w, "git", "rev-parse", "HEAD", env=self.env)
        for merge in self.merges():
            sh(w, "git", "reset", "-q", "--hard", before, env=self.env)
            self.x_is(state="open", merged_at=None)
            self.hd("ready", slug)
            self.x_is(state="closed", merged_at="then", merge_commit_sha=merge)
            self.git("server", "update-ref", "refs/remotes/origin/main", merge)
            lacks(merge)
            sh(w, "git", "merge", "-q", "--no-edit", merge, env=self.env)
            (self.d / "state/ok/server" / (sh(w, "git", "rev-parse", "HEAD^{tree}", env=self.env) + "-alone")).unlink()   # the same tree as before
            passes()
            self.assertEqual(told(), merge)
        g = self.github()   # and once its own PR is merged it takes nothing more
        g["parts"] = {"feat/y": {**g["pr"], "number": 8}}
        (self.d / "github.json").write_text(json.dumps(g))
        sh(w, "git", "reset", "-q", "--hard", before, env=self.env)
        self.hd("ready", slug)
        self.assertNotIn("lacks", self.hd("show", slug))

    def y_ready(self, **files) -> str:
        """The package of feat/y, on the head of feat/x, with a commit of its own: marked, checked alone and judged. Its head."""
        slug, d = "pr-feat-y-server", self.d / "changes/pr-feat-y-server"
        if not d.exists():
            d.mkdir(parents=True)
            (d / "criteria.json").write_text('[{"id": "judged", "text": "claims hold", "source": "upstream"}]')
            (d / "pr-title.txt").write_text("feat: y\n")
            (d / "pr-body.md").write_text("Depends on #7. By hand.\n\nOf an earlier head.\n\n## Summary\ny\n")
            (d / "pr-comment.md").write_text("Did y.\n")
            self.git("server", "worktree", "add", "-q", "-b", "feat/y", f".worktrees/{slug}", "feat/x")
        if files:
            self.commit(slug, **files)
        self.hd("ready", slug)
        self.land(slug, "--check")
        self.judge(slug)
        return self.git("server", "rev-parse", "feat/y")

    def out(self) -> str:
        """The card of feat/y, approved and published."""
        card = self.hd("card", "feat/y")
        self.hd("approve", "feat/y", card.split("@")[1][:7])
        self.assertIn("published: Up/server#8", self.hd("publish", "feat/y"))
        return card

    def opens(self, base, head, number=8) -> str:
        return ("Depends on #7, which should be merged first.\n\n"
                f"[Only this PR's changes](https://github.com/Up/server/pull/{number}/files/{base}..{head}): 1 commit and 1 file. ")

    def test_a_pr_on_an_open_one_goes_out_ready_with_a_link_to_its_own_changes_until_the_merge(self):
        self.builds()
        slug, w = "pr-feat-y-server", self.d / "server/.worktrees/pr-feat-y-server"
        base, y8 = self.git("server", "rev-parse", "feat/x"), lambda: self.github()["parts"]["feat/y"]
        head = self.y_ready(b_txt="1\n")
        card = self.hd("card", "feat/y")
        self.assertIn(self.opens(base, head, "<its number>"), card)
        self.assertNotIn("By hand", card)
        self.assertNotIn("earlier head", card)
        self.assertIn("## Summary\ny", card)
        self.assertIn("ready for review", card)
        self.hd("approve", "feat/y", head[:7])
        (self.d / "kill").write_text("before PATCH")   # the PR is open, its link not written yet
        self.hd("publish", "feat/y", ok=-9)
        self.assertEqual(y8()["body"], "Depends on #7, which should be merged first.\n\n## Summary\ny\n")
        self.assertIn("steps left: hd publish feat/y", self.hd())
        (self.d / "kill").write_text("after PATCH")   # written, and not logged
        self.hd("publish", "feat/y", ok=-9)
        self.assertIn("published", self.hd("publish", "feat/y"))
        self.assertTrue(y8()["body"].startswith(self.opens(base, head)), y8()["body"])
        self.assertEqual((y8()["draft"], self.github().get("comments8")), (False, None))
        waits = f"wait     {slug}  #8 waits for the merge of #7"
        self.assertIn(waits, self.hd())
        self.assertNotIn("hd card feat/y", self.hd())

        moved = self.commit("pr-feat-x-server", c_txt="1\n")   # the base moves: the link moves with it
        g = self.github()
        g["pr"]["head"]["sha"] = moved
        (self.d / "github.json").write_text(json.dumps(g))
        sh(w, "git", "merge", "-q", "--no-edit", "feat/x", env=self.env)
        head = self.y_ready()
        self.assertIn(f"card     feat/y @{head[:7]} is ready to draw", self.hd())
        card = self.out()
        self.assertIn(self.opens(moved, head), card)
        self.assertIn("comment   ── text ──\nDid y.", card)   # the PR was there before
        g = self.github()
        g["parts"]["feat/y"]["head"]["sha"] = head
        (self.d / "github.json").write_text(json.dumps(g))
        self.assertIn(waits, self.hd())

        self.git("server", "checkout", "-q", "--detach", "refs/remotes/origin/main")   # the squash, without a file the PR had
        self.git("server", "merge", "-q", "--squash", "feat/x")
        self.git("server", "rm", "-qf", "c.txt")
        self.git("server", "commit", "-qm", "feat: x (#7)")
        squash = self.git("server", "rev-parse", "HEAD")
        self.git("server", "update-ref", "refs/remotes/origin/main", squash)
        self.x_is(state="closed", merged_at="then", merge_commit_sha=squash)
        self.assertIn(f"lacks feat/x at {squash[:9]}", self.next(slug))
        sh(w, "git", "merge", "-q", "--no-edit", squash, env=self.env)
        self.assertIn("upstream main's c.txt, which no commit of its own changes", self.hd("ready", slug, ok=1))
        sh(w, "git", "rm", "-q", "c.txt", env=self.env)
        sh(w, "git", "commit", "-qm", "take main's", env=self.env)
        self.assertEqual(self.git("server", "diff", "--name-only", squash, "feat/y"), "b.txt")
        self.y_ready()
        card = self.out()
        self.assertNotIn("Depends on", card)
        self.assertEqual((y8()["draft"], y8()["body"]), (False, "## Summary\ny\n"))
        self.assertNotIn("feat/y", self.hd())

    def test_a_published_package_takes_a_new_head_beneath_it_only_with_what_else_it_needs(self):
        from unittest import mock

        import facts
        import publish
        self.builds()
        slug, w = "pr-feat-y-server", self.d / "server/.worktrees/pr-feat-y-server"
        run, waits = f'Agent(dev, "hd show {slug} code")', f"wait     {slug}  #8 waits for the merge of #7"
        self.y_ready(b_txt="1\n")
        first = self.git("server", "rev-parse", "feat/x")

        def moves(**files):
            at = self.commit("pr-feat-x-server", **files)
            self.x_is(head={"sha": at})
            return at

        def lacks(at):
            self.assertIn(run, self.next(slug))
            self.assertIn(f"lacks feat/x at {at[:9]}", self.next(slug))
            self.assertNotIn(waits, self.hd())
        lacks(moves(c_txt="1\n"))   # not published yet
        sh(w, "git", "merge", "-q", "--no-edit", "feat/x", env=self.env)
        head = self.y_ready()
        self.hd("approve", "feat/y", self.hd("card", "feat/y").split("@")[1][:7])
        (self.d / "kill").write_text("before PATCH")   # the PR is open, its link not written yet
        self.hd("publish", "feat/y", ok=-9)
        moved = moves(c_txt="2\n")
        self.assertIn("steps left: hd publish feat/y", self.hd())   # what the user approved goes on
        self.assertIn("published", self.hd("publish", "feat/y"))
        self.assertIn(waits, self.hd())
        self.assertNotIn(run, self.hd())
        self.assertNotIn("lacks", self.hd("show", slug))

        g = self.github()   # a red check at that head
        (self.d / "github.json").write_text(json.dumps({**g, "check": "failure"}))
        lacks(moved)
        (self.d / "github.json").write_text(json.dumps(g))
        self.assertIn(waits, self.hd())
        main = self.git("server", "rev-parse", "refs/remotes/origin/main")   # upstream main rewrote a file of its own
        self.git("server", "checkout", "-q", "--detach", main)
        (self.server / "b.txt").write_text("main's\n")
        self.git("server", "add", "b.txt")
        self.git("server", "commit", "-qm", "main's b")
        self.git("server", "update-ref", "refs/remotes/origin/main", "HEAD")
        lacks(moved)
        self.git("server", "update-ref", "refs/remotes/origin/main", main)
        self.assertIn(waits, self.hd())
        repo = facts.Repo("server", str(self.server), "fork", "staging", "refs/remotes/origin/main", upstream="Up/server", gamevals=True)
        c = facts.Change(slug, repo, "/none", "y", feature="feat/y", members=("y",))
        for gone, keeps in (([], True), (["obj.y 5 (z)"], False)):   # upstream main gave its number away
            with mock.patch.multiple(facts, pull=lambda p: {"state": "open", "head": head}, lost=lambda *a: gone), mock.patch.object(publish, "checks", lambda *a: None):
                self.assertEqual(facts.keeps(None, {}, c), keeps)

        self.change("y2", feature="feat/y")   # a finding's change landed: one run takes both
        self.commit("y2", d_txt="1\n")
        self.hd("ready", "y2")
        self.judge("y2")
        self.land("y2")
        self.assertIn(run, self.next(slug))
        self.assertRegex(self.next(slug), rf"lacks y2 \(.*\); feat/x at {moved[:9]}")
        self.commit(slug, d_txt="1\n")
        self.assertIn(f"feat/x at {moved[:9]}", self.hd("ready", slug, ok=1))
        sh(w, "git", "reset", "-q", "--hard", head, env=self.env)

    def test_a_published_pr_waits_and_gets_its_card_at_the_merge_though_its_head_is_the_same(self):
        import types
        from unittest import mock

        import facts
        import hd
        import store
        server = facts.Repo("server", "/", "origin", "main", "refs/remotes/origin/main", upstream="Up/server")
        c = facts.Change("pr-feat-y-server", server, "/none", "y", feature="feat/y", members=("y",))
        db = store.connect(str(self.d / "same.db"))
        db.execute("INSERT INTO card(feature, head, steps_json, texts_json, digest, at) VALUES ('feat/y', 'h', '[]', ?, 'd', 'then')", (json.dumps({c.slug: {"needs": "Up/library#3"}}),))
        db.execute("INSERT INTO approval(card, at, spent_at, spent_why) VALUES (1, 'then', 'then', 'published')")
        cfg = types.SimpleNamespace(bots=())
        pr = {"number": 8, "state": "open", "draft": False, "merged_at": None, "head": "h"}

        def listed(needs):
            with mock.patch.multiple(facts, pull=lambda p: pr, depends=lambda *a: needs, tip=lambda p: "h"), mock.patch.object(hd.publish, "comments", lambda *a: []):
                return hd.feature_lines(cfg, {}, db, {c.slug: (c, facts.Step("card"))})
        self.assertEqual(listed("Up/library#3"), ["wait     pr-feat-y-server  #8 waits for the merge of Up/library#3"])
        self.assertEqual(listed(""), ["card     feat/y @h is ready to draw: hd card feat/y"])
        db.execute("UPDATE card SET texts_json=?", (json.dumps({c.slug: {}}),))   # published without it
        self.assertEqual(listed(""), [])

    def test_a_head_on_several_prs_is_told_from_all_of_them(self):
        import subprocess

        import facts
        repo = facts.Repo("server", str(self.server), "fork", "staging", "refs/remotes/origin/main")
        made = lambda slug, at, **files: (self.git("server", "worktree", "add", "-q", "-b", slug, f".worktrees/{slug}", at), self.commit(slug, **files))[1]
        core = made("core", "origin/main", core_txt="1\n")
        a, b = made("a", core, a_txt="1\n", both_txt="a\n"), made("b", core, b_txt="1\n", both_txt="b\n")
        self.git("server", "worktree", "add", "-q", "-b", "y", ".worktrees/y", a)
        w = self.server / ".worktrees/y"
        subprocess.run(["git", "merge", "-q", b], cwd=w, env=self.env, capture_output=True)   # both.txt conflicts
        (w / "both.txt").write_text("a\nb\n")
        sh(w, "git", "add", ".", env=self.env)
        sh(w, "git", "commit", "-qm", "merge b", env=self.env)
        head = self.commit("y", y_txt="1\n")
        self.assertEqual(set(facts.parts_of(repo, head, core, a, b)), {a, b})
        since = facts.told_from(repo, head, core, a, b)
        self.assertEqual(since, facts.told_from(repo, head, b, a))   # the same commit whenever it is asked
        self.assertEqual(self.git("server", "diff", "--name-only", since, head).split(), ["both.txt", "y.txt"])   # what it made of their conflict is its own
        self.assertEqual(facts.told_from(repo, head, core, a), a)
        joint = self.git("server", "rev-parse", f"{head}^")
        self.assertEqual(facts.joint(repo, head, core, a, b), joint)   # what GitHub can show the rest from: a commit of the PR
        b2 = self.commit("b", b_txt="2\n")
        sh(w, "git", "merge", "-q", "-m", "b2 onto its own", b2, env=self.env)
        apart = sh(w, "git", "rev-parse", "HEAD", env=self.env)
        self.assertEqual(facts.joint(repo, apart, core, a, b2), "")
        self.assertEqual(facts.joint(repo, apart, core, a, b), joint)
        self.git("server", "worktree", "add", "-q", "--detach", ".worktrees/j", joint)
        j = self.server / ".worktrees/j"
        sh(j, "git", "merge", "-q", "-m", "both", b2, env=self.env)
        both = sh(j, "git", "rev-parse", "HEAD", env=self.env)
        sh(w, "git", "reset", "-q", "--hard", head, env=self.env)
        sh(w, "git", "merge", "-q", "-m", "take both", both, env=self.env)
        self.assertEqual(facts.joint(repo, sh(w, "git", "rev-parse", "HEAD", env=self.env), core, a, b2), both)

    def test_only_a_pr_of_another_feature_holds_a_package(self):
        import types
        from unittest import mock
        import facts
        repo = lambda key, **kw: facts.Repo(key, "/", "origin", "main", "refs/remotes/origin/main", upstream=f"Up/{key}", **kw)
        server, client, library = repo("server"), repo("client", releases=(("a", "a"),)), repo("library")
        cfg = types.SimpleNamespace(changes="/none", repos={"server": server, "client": client, "library": library})

        def of(what, prs, member, *others, lacks=()):
            all = {c.slug: c for c in (member, *others)}
            package = next(p for p in facts.packages(cfg, all).values() if member.slug in p.members)
            with mock.patch.multiple(facts, pull=lambda p: prs.get(p.feature, {}), tip=lambda p: "head", landing=lambda cfg, c: c.slug, unpicked=lambda r, sha, at: sha in lacks):
                return what(cfg, all, package)
        waits = lambda *cs, **kw: of(facts.unopened, {}, *cs, **kw)
        c = lambda slug, r=server, **kw: facts.Change(slug, r, "/none", slug, **kw)
        y = c("y", feature="feat/y", deps=("x",))
        self.assertIn("members build on feat/x", waits(y, c("x", feature="feat/x")))
        self.assertIn("members build on feat/z", waits(y, c("x", feature="feat/x", replaced=("feat/z",)), c("z", feature="feat/z")))   # its own PR never merges
        self.assertEqual(waits(y, c("x", feature="feat/y")), "")   # it is a member too
        self.assertEqual(waits(y, c("x")), "")   # fork-only: no PR will bring it
        self.assertEqual(waits(y, c("x", feature="feat/x", closed="dropped")), "")
        self.assertEqual(waits(c("v", client, feature="release/1", deps=("x",)), c("x", feature="feat/x")), "")   # a release stands on live

        pr = lambda n, **kw: {"number": n, "state": "open", "merged_at": None, "head": "head", **kw}
        x, x2, w = c("x", feature="feat/x"), c("x2", feature="feat/x"), c("w", feature="feat/w", deps=("x",))
        self.assertEqual(of(facts.unopened, {"feat/x": pr(1)}, y, x, x2, lacks=["x2"]), "")   # not what y needs
        self.assertIn("its package lacks x", of(facts.unopened, {"feat/x": pr(1)}, y, x, x2, lacks=["x"]))
        both = c("y", feature="feat/y", deps=("x", "w", "l"))
        there = {"feat/x": pr(1), "feat/w": pr(2), "feat/l": pr(3)}
        self.assertEqual(of(facts.depends, there, both, x, w, c("l", library, feature="feat/l")), "#2, Up/library#3")   # w builds on x
        self.assertEqual(of(facts.depends, {**there, "feat/w": pr(2, state="closed", merged_at="then", merge="m")}, both, x, w), "#1")
        self.assertEqual([p.feature for p, _ in of(facts.beneath, there, both, x, w, c("l", library, feature="feat/l"))], ["feat/x", "feat/w"])   # a branch holds no commit of another repo

    def test_the_first_parts_are_those_that_build_on_no_other_named_one(self):
        import types
        from unittest import mock

        import facts
        server = facts.Repo("server", "/", "origin", "main", "refs/remotes/origin/main", upstream="Up/server")
        cfg = types.SimpleNamespace(changes="/none", repos={"server": server})
        there = {"state": "open", "merged_at": None}

        def waits(prs, *cs):
            all = {c.slug: c for c in cs}
            with mock.patch.object(facts, "pull", lambda p: prs.get(p.feature, {})):
                return facts.unreplaced(cfg, all, facts.packages(cfg, all)["pr-feat-x-server"])
        c = lambda slug, *deps, f="", **kw: facts.Change(slug, server, "/none", slug, feature=f or f"feat/{slug}", deps=deps, **kw)
        x = c("x", replaced=("feat/a", "feat/b"))
        self.assertEqual(waits({"feat/a": there}, x, c("a"), c("b", "a")), "")
        self.assertEqual(waits({"feat/b": there}, x, c("a"), c("b", "a")), "no open PR yet of feat/a")
        self.assertEqual(waits({"feat/a": there}, x, c("a"), c("b")), "no open PR yet of feat/b")   # neither builds on the other: both are first
        self.assertEqual(waits({"feat/a": there}, x, c("a", "w"), c("w"), c("b", "a")), "")   # what it builds on takes no part in the replacement
        self.assertEqual(waits({"feat/a": there}, x, c("a"), c("a2", "b", f="feat/a"), c("b", "a")), "no open PR yet of feat/b")   # each builds on the other
        self.assertEqual(waits({"feat/a": there}, x, c("a"), c("b", closed="dropped")), "no open PR yet of feat/b")   # nothing is left of it

    def test_a_held_feature_has_no_card(self):
        self.package()
        self.hd("hold", "feat/x", "later")
        self.assertIn("is held: later", self.hd("card", "feat/x", ok=1))

    def test_a_push_to_an_open_pr_has_no_card_without_its_comment_and_a_new_pr_needs_none(self):
        self.package()
        said = self.d / "changes/pr-feat-x-server/pr-comment.md"
        said.unlink()
        card = self.hd("card", "feat/x")   # a new PR
        self.hd("approve", "feat/x", card.split("@")[1][:7])
        self.hd("publish", "feat/x")
        self.commit("pr-feat-x-server", b_txt="1\n")
        self.hd("ready", "pr-feat-x-server")
        self.land("pr-feat-x-server", "--check")
        self.judge("pr-feat-x-server")
        self.assertIn("pushes to #7 and says nothing there", self.hd("card", "feat/x", ok=1))
        said.write_text("Did b.\n")
        self.assertIn("Did b.", self.hd("card", "feat/x"))

    def test_a_maintainers_comment_is_triaged_into_a_change_of_the_feature(self):
        head = self.package()
        self.hd("card", "feat/x")
        self.hd("approve", "feat/x", head[:7])
        self.hd("publish", "feat/x")
        g = self.github()
        g["comments"].append({"id": 900, "body": "Why two?", "user": {"login": "m", "type": "User"}, "created_at": "2026-12-26", "html_url": "https://x/900"})
        (self.d / "github.json").write_text(json.dumps(g))
        self.assertIn("triage 900 #7 m: 'Why two?'", self.next("900"))
        self.hd("triage", "900", "finding")
        self.assertIn("> Why two?", (self.d / "changes/server-7-c900/change.md").read_text())
        self.assertIn("members not landed: server-7-c900", self.next("pr-feat-x-server"))
        self.assertNotIn("triage", self.hd())

    def test_a_finding_names_what_refuses_it_next_time_before_it_is_ready(self):
        self.package()
        self.change("x2")
        self.commit("x2", two="2\n")
        self.hd("ready", "x2")   # no finding: nothing is asked
        import store
        store.connect(str(self.d / "state/hd.db")).execute("INSERT INTO finding(comment_id, repo, pr, triage, change) VALUES (900, 'o/r', 7, 'finding', 'x2')")
        self.assertIn("answers a finding", self.hd("ready", "x2", ok=1))
        for bad in ("nothing", "none:", "scenario: no-such"):
            self.assertIn("--next is", self.hd("ready", "x2", "--next", bad, ok=1))
        self.hd("ready", "x2", "--next", "rule: upstream/lazy")
        self.assertIn("refused_by: 'rule: upstream/lazy'", (self.d / "changes/x2/change.md").read_text())
        self.hd("ready", "x2")   # said once

    def test_a_bots_review_is_triaged_whatever_the_package_waits_for_and_a_reporters_never(self):
        head = self.package()
        self.hd("card", "feat/x")
        self.hd("approve", "feat/x", head[:7])
        self.hd("publish", "feat/x")
        self.change("x2", feature="feat/x")
        self.assertIn("members not landed: x2", self.next("pr-feat-x-server"))   # the package waits, as after a first finding
        (self.d / "hd.yaml").write_text(json.dumps({**self.cfg, "bots": ["ci[bot]"]}))
        g = self.github()
        says = lambda id, login, body: {"id": id, "body": body, "user": {"login": login, "type": "Bot"}, "created_at": "2026-12-26", "html_url": f"https://x/{id}"}
        g["comments"] += [says(1000 + n, "ci[bot]", "Check failed") for n in range(120)] + [says(900, "review[bot]", "Required changes")]   # past GitHub's first page
        (self.d / "github.json").write_text(json.dumps(g))
        for listed in (self.hd(), self.hd("--fetch")):   # --fetch: one pass of --follow
            self.assertEqual([l.split()[:4] for l in listed.splitlines() if l.startswith("triage")], [["triage", "900", "#7", "review[bot]:"]])
        self.hd("triage", "900", "ack")
        self.assertNotIn("triage", self.hd())


if __name__ == "__main__":
    unittest.main()
