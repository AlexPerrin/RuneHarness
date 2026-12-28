import hashlib
"""A feature's package to its card, the user's approval and the publish, by the real commands over a fake `gh`."""
import json
import os
import unittest

from tests.sandbox import Sandbox, sh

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
    s["pr"] = {"number": 7, "state": "open", "draft": True, "title": data["title"], "body": data["body"], "merged_at": None, "node_id": "N7",
               "head": {"sha": os.popen(f"git -C {d}/server-fork.git rev-parse " + data["head"].split(":")[1]).read().strip()}}
    out(201, s["pr"])
for branch, pr in s.get("parts", {}).items():   # the PRs of the features that replace feat/x
    if f"/pulls?head=AlexPerrin:{branch}&" in url: out(200, [pr])
    if url.endswith(f"/pulls/{pr['number']}"): out(200, pr)
if "/pulls?" in url: out(200, [s["pr"]] if s["pr"] and ("/server/" not in url or ":feat/x&" in url) else [])
if url.endswith("/pulls/7") and method == "PATCH": s["pr"].update(data); out(200, s["pr"])
if url.endswith("/pulls/7"): out(200, s["pr"])
if url.endswith("/issues/7/comments") and method == "POST":
    s["comments"].append({"id": 100 + len(s["comments"]), "body": data["body"], "user": {"login": "AlexPerrin", "type": "User"}, "created_at": f"2026-12-25T0{len(s['comments'])}", "html_url": "u"})
    out(201, s["comments"][-1])
if "/issues/7/comments?per_page=100&page=" in url: n = 100 * int(url.rsplit("=", 1)[1]); out(200, s["comments"][n - 100:n])
if "/issues/7/comments?per_page=100&since=" in url: out(200, s["comments"])
if "/pulls/7/comments?" in url: out(200, [])
if "/check-runs" in url: out(200, {"check_runs": [{"name": "build", "status": "completed", "conclusion": s["check"]}]})
if url.endswith("/status"): out(200, {"statuses": []})
if url == "graphql": s["pr"]["draft"] = False; out(200, {"data": {}})
out(404, {})
"""


class Publish(Sandbox):
    def setUp(self):
        super().setUp()
        (self.d / "bin").mkdir()
        (self.d / "bin/gh").write_text(GH)
        (self.d / "bin/gh").chmod(0o755)
        self.env["PATH"] = f"{self.d}/bin:{os.environ['PATH']}"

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
        for text in ("push " + head[:7], "open draft PR feat/x", "## Summary", "Did x.", "ready for review", f"approve feat/x {head[:7]}"):
            self.assertIn(text, card)
        self.hd("publish", "feat/x", ok=1)
        self.assertEqual(self.github()["writes"], [])
        self.hd("approve", "feat/x", "0" * 7, ok=1)
        self.hd("approve", "feat/x", head[:7])
        (self.d / "changes/pr-feat-x-server/pr-comment.md").write_text("Changed after the yes.\n")
        self.assertIn("publish feat/x", self.next("feat/x"))
        self.assertIn("published: Up/server#7", self.hd("publish", "feat/x"))
        g = self.github()
        self.assertEqual([w[0] for w in g["writes"]], ["POST", "POST", "POST"])   # the PR, the comment, ready
        self.assertEqual((g["pr"]["draft"], g["comments"][0]["body"]), (False, "Did x."))
        self.assertEqual(sh(self.d / "server-fork.git", "git", "rev-parse", "feat/x", env=self.env), head)

    def test_a_stopped_publish_goes_on_from_its_next_step(self):
        head = self.package()
        self.hd("card", "feat/x")
        self.hd("approve", "feat/x", head[:7])
        (self.d / "github.json").write_text(json.dumps({"pr": None, "comments": [], "writes": [], "check": "failure"}))
        self.assertIn("CI at", self.hd("publish", "feat/x"))
        g = self.github()
        self.assertEqual(len(g["writes"]), 1)
        g["check"] = "success"
        (self.d / "github.json").write_text(json.dumps(g))
        self.assertIn("published", self.hd("publish", "feat/x"))
        self.assertEqual([w[0] for w in self.github()["writes"]], ["POST", "POST", "POST"])   # the PR was opened once

    def test_a_refused_write_spends_the_approval(self):
        head = self.package()
        self.hd("card", "feat/x")
        self.hd("approve", "feat/x", head[:7])
        (self.d / "refuse").write_text("")
        self.assertIn("refused", self.hd("publish", "feat/x"))
        self.hd("publish", "feat/x", ok=1)
        self.assertIn("the last publish was refused", self.hd("card", "feat/x"))

    def test_a_release_is_a_card_of_the_live_commit_its_notes_and_the_files_it_names(self):
        self.change("v", track="client", feature="release/0.2")
        self.commit("v", repo="client", VERSION="0.2\n")
        self.hd("ready", "v")
        self.judge("v")
        self.land("v")
        slug = "pr-release-0.2-client"
        d = self.d / "changes" / slug
        d.mkdir(parents=True)
        (d / "criteria.json").write_text('[{"id": "judged", "text": "the artifact is the one tested", "source": "the user"}]')
        (d / "release-tag.txt").write_text("243.3-v2\n")
        (d / "release-title.txt").write_text("osrs-runelite 243.3-v2\n")
        (d / "release-notes.md").write_text("Needs a revision-243 server.\n")
        self.git("client", "fetch", "-q", "origin")
        head = self.git("client", "rev-parse", "origin/main")
        self.git("client", "branch", "release/0.2", head)
        self.hd("ready", slug)
        self.judge(slug)
        self.assertIn("hd card: pr-release-0.2-client needs release-tag.txt and the files", self.hd("card", "release/0.2", ok=1))
        assets = self.d / "evidence" / slug / "assets"
        assets.mkdir(parents=True)
        (assets / "osrs-runelite-243.3-v2.apk").write_text("apk")
        (d / "release-tag.txt").write_text("243.3-v0.1.3\n")
        self.assertIn("a release is tagged <OSRS build>-v<n>, as 243.3-v1", self.hd("card", "release/0.2", ok=1))
        (d / "release-tag.txt").write_text("243.3-v3\n")
        self.assertIn("the next release of build 243.3 is 243.3-v2", self.hd("card", "release/0.2", ok=1))
        (d / "release-tag.txt").write_text("243.4-v1\n")
        self.assertIn("has not passed the release replay", self.hd("card", "release/0.2", ok=1))
        (self.d / "stack").mkdir(exist_ok=True)
        (self.d / "stack" / "release-replayed").write_text(hashlib.sha256(b"apk").hexdigest() + "\n")
        self.hd("card", "release/0.2")
        (d / "release-tag.txt").write_text("243.3-v2\n")
        card = self.hd("card", "release/0.2")
        for text in ("Up/client release 243.3-v2", f"tag 243.3-v2 at {head[:7]}", "Needs a revision-243 server.", "attach osrs-runelite-243.3-v2.apk   sha256 "):
            self.assertIn(text, card)
        self.assertFalse((self.d / "github.json").exists() and self.github()["writes"])
        self.hd("approve", "release/0.2", head[:7])
        (assets / "osrs-runelite-243.3-v2.apk").write_text("another build")
        self.assertIn("is not the file the card named", self.hd("publish", "release/0.2"))
        self.assertEqual(self.github()["releases"][-1]["draft"], True)   # nothing was released
        (assets / "osrs-runelite-243.3-v2.apk").write_text("apk")
        self.hd("card", "release/0.2")
        self.hd("approve", "release/0.2", head[:7])
        self.assertIn("published", self.hd("publish", "release/0.2"))
        self.assertEqual(sh(self.d / "client-up.git", "git", "rev-parse", "243.3-v2", env=self.env), head)
        self.assertEqual((self.d / "uploads").read_text(), "243.3-v2 osrs-runelite-243.3-v2.apk Up/client\n")
        self.assertEqual(self.github()["releases"][-1]["draft"], False)
        self.assertEqual([w[1] for w in self.github()["writes"]], ["releases", "releases/1"])   # one draft, though two publishes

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
                self.assertEqual(([c["body"] for c in g["comments"]], g["pr"]["state"]), (["Did x.", self.COMMENT], "closed"))

    def test_a_refused_close_is_drawn_again_and_its_comment_is_not_posted_twice(self):
        self.first()
        self.hd("approve", "feat/x", self.closing())
        (self.d / "kill").write_text("before PATCH")
        self.hd("publish", "feat/x", ok=-9)
        (self.d / "refuse").write_text("")
        self.assertIn("refused", self.hd("publish", "feat/x"))
        (self.d / "refuse").unlink()
        self.assertIn("the last publish was refused", self.hd("card", "feat/x"))
        self.hd("approve", "feat/x", self.closing())
        self.assertIn("published", self.hd("publish", "feat/x"))
        self.assertEqual([c["body"] for c in self.github()["comments"]], ["Did x.", self.COMMENT])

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

    def test_a_package_waits_until_upstream_main_holds_the_feature_a_member_builds_on(self):
        self.package()   # feat/x: x is on staging and its PR is not merged
        self.change("y", feature="feat/y", deps="x")
        self.assertIn('Agent(dev, "hd show y code")', self.next("y"))   # the member itself waits for no PR
        self.commit("y", b_txt="1\n")
        self.hd("ready", "y")
        self.judge("y")
        self.land("y")
        waits = "wait pr-feat-y-server server P2 runs 0 members build on feat/x: its PR is not in Up/server's main yet"
        built = 'Agent(dev, "hd show pr-feat-y-server code")'
        self.assertIn(waits, self.next("pr-feat-y-server"))   # no PR at all
        main = self.git("server", "rev-parse", "refs/remotes/origin/main")

        def pr(**kw):
            (self.d / "github.json").write_text(json.dumps({"comments": [], "writes": [], "check": "success", "releases": [], "pr": {
                "number": 7, "state": "closed", "draft": False, "title": "feat: x", "body": "", "node_id": "N7", "head": {"sha": "0" * 40}, "merged_at": None, "merge_commit_sha": None, **kw}}))
        pr(state="open", merge_commit_sha=main)   # GitHub's trial merge of an open PR is no merge
        self.assertIn(waits, self.next("pr-feat-y-server"))
        pr()   # closed, not merged
        self.assertIn(waits, self.next("pr-feat-y-server"))
        for how in (["--squash"], ["--no-ff", "-m", "Merge feat/x"]):
            self.git("server", "checkout", "-q", "--detach", main)
            self.git("server", "merge", "-q", *how, "feat/x")
            if how == ["--squash"]:
                self.git("server", "commit", "-qm", "feat: x (#7)")
            merge = self.git("server", "rev-parse", "HEAD")
            pr(merged_at="then", merge_commit_sha=merge)
            self.git("server", "update-ref", "refs/remotes/origin/main", main)
            self.assertIn(waits, self.next("pr-feat-y-server"))   # merged, and this clone has not fetched it: nothing applies yet
            self.git("server", "update-ref", "refs/remotes/origin/main", merge)
            self.assertIn(built, self.next("pr-feat-y-server"))
        (self.d / "bin/gh").write_text("#!/bin/sh\nexit 1\n")
        self.assertIn("members build on feat/x: GitHub did not answer", self.next("pr-feat-y-server"))

    def test_only_a_pr_of_another_feature_holds_a_package(self):
        import types
        from unittest import mock
        import facts
        repo = lambda key, **kw: facts.Repo(key, "/", "origin", "main", "refs/remotes/origin/main", upstream=f"Up/{key}", **kw)
        server, client = repo("server"), repo("client", releases=True)
        cfg = types.SimpleNamespace(changes="/none", repos={"server": server, "client": client})

        def waits(member, *others):
            all = {c.slug: c for c in (member, *others)}
            package = next(p for p in facts.packages(cfg, all).values() if member.slug in p.members)
            with mock.patch.object(facts, "merged", lambda p: False):
                return facts.unmerged(cfg, all, package)
        c = lambda slug, r=server, **kw: facts.Change(slug, r, "/none", slug, **kw)
        y = c("y", feature="feat/y", deps=("x",))
        self.assertIn("members build on feat/x", waits(y, c("x", feature="feat/x")))
        self.assertIn("members build on feat/z", waits(y, c("x", feature="feat/x", replaced=("feat/z",)), c("z", feature="feat/z")))   # its own PR never merges
        self.assertEqual(waits(y, c("x", feature="feat/y")), "")   # it is a member too
        self.assertEqual(waits(y, c("x")), "")   # fork-only: no PR will bring it
        self.assertEqual(waits(y, c("x", feature="feat/x", closed="dropped")), "")
        self.assertEqual(waits(c("v", client, feature="release/1", deps=("x",)), c("x", feature="feat/x")), "")   # a release stands on live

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
