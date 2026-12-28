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
if "/pulls?" in url: out(200, [s["pr"]] if s["pr"] and ("/server/" not in url or ":feat/x&" in url) else [])
if url.endswith("/pulls/7") and method == "PATCH": s["pr"].update(data); out(200, s["pr"])
if url.endswith("/pulls/7"): out(200, s["pr"])
if url.endswith("/issues/7/comments") and method == "POST":
    s["comments"].append({"id": 100 + len(s["comments"]), "body": data["body"], "user": {"login": "AlexPerrin", "type": "User"}, "created_at": f"2026-12-25T0{len(s['comments'])}", "html_url": "u"})
    out(201, s["comments"][-1])
if url.endswith("/issues/7/comments"): out(200, s["comments"])
if "/issues/7/comments?per_page=100&since=" in url: out(200, s["comments"])
if url.endswith("/pulls/7/comments"): out(200, [])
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
        self.judge("pr-feat-x-server")
        return head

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

    def part(self, name, ready=True):
        """A feature that replaces another: landed, its package passed when ready."""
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
        if ready:
            self.judge(slug)

    COMMENT = "Closing this PR, replaced by:\n\n- feat: part y\n- feat: part z"

    def closing(self) -> str:
        """The closing card drawn: what an approval of it names."""
        return self.hd("card", "feat/x").split("@")[1][:7]

    def test_a_replaced_feature_waits_for_the_cards_of_its_parts_then_comments_and_closes(self):
        self.published()
        self.part("y")
        self.part("z", ready=False)
        writes = len(self.github()["writes"])
        self.hd("replaced", "feat/x", "feat/y", "feat/z")
        self.assertIn("no card yet of feat/z", self.next("pr-feat-x-server"))
        self.assertEqual(self.next("feat/x"), "")
        self.hd("card", "feat/x", ok=1)
        self.judge("pr-feat-z-server")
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
        self.published()
        self.part("y")
        self.part("z")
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
        self.published()
        self.part("y")
        self.part("z")
        self.hd("replaced", "feat/x", "feat/y", "feat/z")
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
        part = lambda f, up="Up/server": types.SimpleNamespace(feature=f, repo=types.SimpleNamespace(upstream=up), read=lambda n: f"feat: {f}\n")
        prs = {"a": {"number": 8, "state": "open", "merged_at": None, "title": "feat: a, live"}, "b": {}, "c": {"number": 9, "state": "closed", "merged_at": None, "title": "old"},
               "d": {"number": 3, "state": "closed", "merged_at": "then", "title": "feat: d"}, "e": None}
        with mock.patch.object(publish, "pr_of", lambda p: prs[p.feature]):
            self.assertEqual(publish.replacement(part("x"), [part("a"), part("b"), part("c"), part("d", "Up/central")]).splitlines()[2:],
                             ["- feat: a, live (#8)", "- feat: b", "- feat: c", "- feat: d (Up/central#3)"])
            self.assertIsNone(publish.replacement(part("x"), [part("e")]))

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


if __name__ == "__main__":
    unittest.main()
