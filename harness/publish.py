"""The card and the publish (docs/ARCHITECTURE.md "Orchestrator, runs and publish").

The card is the recorded list of acts and exact texts the user approves: one per feature, covering its sister PRs.
The publish executes publish_step rows in order, skipping those done, with the card's texts, never anything re-read
from the live PR or the change's folder.
"""
import hashlib
import json
import os
import re
import shlex
import subprocess
import time

import facts
from store import ROOT, STATE, now

OWNER = "AlexPerrin"


def transport(method: str, url: str, data=None, headers=()) -> tuple:
    """One GitHub call through gh (its token): (status, headers, body). Tests replace this function."""
    cmd = ["gh", "api", "-i", "-X", method, url] + [a for h in headers for a in ("-H", h)]
    if data is not None:
        cmd += ["--input", "-"]
    r = subprocess.run(cmd, input=json.dumps(data) if data is not None else None, capture_output=True, text=True)
    head, _, body = r.stdout.replace("\r\n", "\n").partition("\n\n")
    lines = head.splitlines()
    m = re.match(r"HTTP/\S+ (\d{3})", lines[0] if lines else "")
    status = int(m.group(1)) if m else 0
    if method == "GET" and status == 200 and r.returncode:   # its body was cut off
        status = 0
    return status, {k.strip().lower(): v.strip() for k, _, v in (l.partition(":") for l in lines[1:])}, body


def wait(seconds):
    time.sleep(seconds)


READS = 5         # times a publish asks for what GitHub does not answer
instead = [""]    # what came in place of the last answer that did not


class NoAnswer(Exception):
    """GitHub did not answer a read of the publish: exit 75, the approval kept."""


def again(what: str, read, *args):
    """A read of the publish, asked again while GitHub does not answer it."""
    for n in range(READS):
        if n:
            wait(30)
        if (got := read(*args)) is not None:
            return got
    raise NoAnswer(f"GitHub did not answer the {what} read ({instead[0]})")


def no_answer(status: int, body: str) -> None:
    instead[0] = f"HTTP {status} {body[:200]}".strip() if status else "no response"


def gh(url: str, unknown=None):
    """GET, conditional on the ETag of the last answer (a 304 costs no quota); None when GitHub did not answer, `unknown` when it
    said that it does not hold the commit asked about. The cache is files under state/gh, deletable at any moment."""
    path = os.path.join(STATE, "gh", hashlib.sha256(url.encode()).hexdigest()[:24] + ".json")
    try:
        kept = json.load(open(path))
    except (OSError, ValueError):
        kept = {}
    status, h, body = transport("GET", url, headers=(f"If-None-Match: {kept['etag']}",) if kept.get("etag") else ())
    if status == 304 and kept:
        return json.loads(kept["body"])
    if status != 200:
        if status == 422 and "No commit found" in body:
            return unknown
        return no_answer(status, body)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".new", "w") as f:
        json.dump({"etag": h.get("etag"), "body": body}, f)
    os.replace(path + ".new", path)
    return json.loads(body)


def pr_of(c):
    """The package's PR by its feature's branch, the open one else the latest: a dict, {} when there is none, None unknown.
    Of a repo that takes releases, its release by its tag."""
    if c.repo.releases:
        rs, tag = gh(f"repos/{c.repo.upstream}/releases?per_page=100"), facts.tag(c)
        r = next((r for r in rs or () if r["tag_name"] == tag), None)
        return rs if rs is None else {"release": r["id"], "merged_at": None if r["draft"] else r["published_at"]} if r else {}
    ps = gh(f"repos/{c.repo.upstream}/pulls?head={OWNER}:{c.feature}&state=all")
    if not ps:
        return ps if ps is None else {}
    p = gh(f"repos/{c.repo.upstream}/pulls/{next((p for p in ps if p['state'] == 'open'), ps[0])['number']}")
    return p and {"number": p["number"], "head": p["head"]["sha"], "draft": p["draft"], "title": p["title"], "body": p["body"], "merged_at": p.get("merged_at"), "merge": p.get("merge_commit_sha"), "state": p["state"]}


def release_name(c) -> str:
    """'' when the package's tag is the next of its OSRS build (<build>-v<n>: 243.3-v1, then 243.3-v2; a new build starts at
    v1), else what it must be. We keep no version of our own."""
    tag = facts.tag(c)
    m = re.fullmatch(r"(\d+\.\d+)-v(\d+)", tag)
    if not m:
        return f"its feature is '{c.feature}': a release's is release/<OSRS build>-v<n>, as release/243.3-v1"
    out = [int(x[1]) for r in gh(f"repos/{c.repo.upstream}/releases?per_page=100") or () if not r["draft"] and (x := re.fullmatch(re.escape(m[1]) + r"-v(\d+)", r["tag_name"]))]
    return "" if int(m[2]) == max(out, default=0) + 1 else f"its feature is {c.feature}: the next release of build {m[1]} is {m[1]}-v{max(out, default=0) + 1}"


def comments(upstream: str, number: int) -> list:
    """Every comment on the PR, and on its lines, oldest first in each: read page by page, for the newest are on the last."""
    out = []
    for kind in ("issues", "pulls"):
        page = 0
        while page == 0 or len(got) == 100:
            page += 1
            got = gh(f"repos/{upstream}/{kind}/{number}/comments?per_page=100&page={page}") or []
            out += got
    return out


def checks(upstream, sha) -> list | None:
    """The latest check run per name at sha plus the commit statuses, as {id, name, status, conclusion}, a status with no id; None when unknown.
    None shows at a commit upstream does not hold yet, as in the first seconds after its push to the fork."""
    runs, st = gh(f"repos/{upstream}/commits/{sha}/check-runs?per_page=100", {"check_runs": []}), gh(f"repos/{upstream}/commits/{sha}/status", {"statuses": []})
    if runs is None or st is None:
        return None
    out = {}
    for r in runs["check_runs"]:   # newest first
        out.setdefault(r["name"], {"id": r["id"], "name": r["name"], "status": r["status"], "conclusion": r["conclusion"]})
    for x in st["statuses"]:
        out.setdefault(x["context"], {"id": None, "name": x["context"], "status": "completed" if x["state"] != "pending" else "in_progress", "conclusion": x["state"]})
    return list(out.values())


def no_workflow(upstream: str) -> bool | None:
    """The upstream has no active workflow, so no check of its own will ever show; None when unknown."""
    ws = gh(f"repos/{upstream}/actions/workflows?per_page=100")
    return ws if ws is None else not any(w["state"] == "active" for w in ws["workflows"])


def red(check: dict) -> bool:
    return check["status"] == "completed" and check["conclusion"] not in ("success", "skipped", "neutral")


def answered(upstream: str, number: int) -> set:
    """Ids (REST id and node id) of others' comments on the PR older than our latest comment there: answered already."""
    cs = comments(upstream, number)
    last = max((c["created_at"] for c in cs if c["user"]["login"] == OWNER), default="")
    return {str(x) for c in cs if c["user"]["login"] != OWNER and c["created_at"] < last for x in (c["id"], c.get("node_id"))}


def card_head(pkgs: list) -> str:
    """What an approval names: the package's head, or for sister PRs a digest of theirs."""
    return pkgs[0]["head"] if len(pkgs) == 1 else hashlib.sha256("".join(sorted(p["head"] for p in pkgs)).encode()).hexdigest()


def takes(c, pr: dict) -> bool:
    """A card of the feature has something to do for this package: its PR is not merged, and a replaced one has a PR to close."""
    return not pr.get("merged_at") and bool(pr or not c.replaced)


def replacement(c, parts: list) -> str | None:
    """The one comment a replaced PR is closed with: each part's title, with its PR where that is open or merged and as plain
    text where it is not (its members' titles while it has no text of its own); None when GitHub did not answer."""
    out = []
    for p in parts:
        pr = pr_of(p)
        if pr is None:
            return None
        there = facts.stands(pr)
        out.append("- " + ((pr["title"] if there else p.read("pr-title.txt").strip()) or p.title)
                   + (f" ({'' if p.repo.upstream == c.repo.upstream else p.repo.upstream}#{pr['number']})" if there else ""))
    return "Closing this PR, replaced by:\n\n" + "\n".join(out)


def package(c, pr, comment="") -> dict:
    """A package as the card takes it: its marked head and the texts in its folder; of a replaced one, the comment it is closed with."""
    if c.replaced:   # its own head for the approval: one given to the PR's commit is not one to close it
        return {"slug": c.slug, "repo": c.repo.key, "head": hashlib.sha256(f"close {pr['head']}".encode()).hexdigest(), "pr": pr, "closing": comment}
    names = [n for n in (os.listdir(c.dir) if os.path.isdir(c.dir) else ()) if n.startswith(("pr-", "release-")) and n.endswith((".md", ".txt"))]
    held = facts.assets(c)
    assets = [{"path": os.path.join(held, n), "sha256": hashlib.sha256(open(os.path.join(held, n), "rb").read()).hexdigest()} for n in facts.attached(c) if os.path.exists(os.path.join(held, n))]   # by name: what else is there is not attached
    return {"slug": c.slug, "repo": c.repo.key, "head": facts.tip(c), "pr": pr or None, "texts": {n: c.read(n) for n in names}, "assets": assets}


NUMBER = "<its number>"   # in a new PR's link until it is open


def own(c, on: list, needs: str = "") -> dict:
    """What of a package's branch is its own, not of the PRs it builds on (`on`: facts.beneath), as the card counts it (own); and while
    it builds on open ones (`needs`: facts.depends), where the diff shows their changes too, a link to its own (link)."""
    head, ats = facts.tip(c), [at for _, at in on]
    base = facts.joint(c.repo, head, *ats) or facts.told_from(c.repo, head, *ats)
    commits = int(facts.git(c.repo.path, "rev-list", "--count", "--no-merges", *facts.own_commits(c, on)))
    files = len(facts.git(c.repo.path, "diff", "--name-only", "--no-renames", base, head).splitlines())
    count = f"{commits} commit{'s' * (commits != 1)} and {files} file{'s' * (files != 1)}"
    out = {"own": f"{count} of its own"}
    if needs:
        out |= {"needs": needs, "link": ""}
        if facts.unmerged(on):
            out["link"] = (f"[Only this PR's changes](https://github.com/{c.repo.upstream}/pull/{NUMBER}/files/{base}..{head}): {count}. The rest of the diff is from "
                           "the open PRs this builds on. Once they are merged I will merge `main` in, which leaves only these changes.")
    return out


def card(db, feature: str, pkgs: list, repos: dict, refusal: str = "") -> int:
    """One card for the feature's packages (sister PRs, one per repo), each pkg {slug, repo, head, pr, texts}: per
    package push (unless its PR is at its head) → pr (open a draft) | edit (title or body differ) → ci (if pushed or
    draft); then the comment of each PR that was there before (pr-comment.md, which every push to one has, then each pr-reply-<id>.md not yet answered: a new
    PR's body says it all) and ready (if new or draft). The body of one that builds on an open PR (own) opens with that and the link to its own changes, which takes an edit
    once a new PR has its number. A replaced one: its comment, then its close. INSERT OR IGNORE the card and its publish_step rows; returns the card id."""
    steps, t, tail, head = [], {}, [], card_head(pkgs)
    for p in pkgs:
        T, pr, texts, k = repos[p["repo"]], p["pr"], p.get("texts", {}), {"repo": p["repo"], "slug": p["slug"]}
        if "closing" in p:
            t[p["slug"]] = {"comment": p["closing"]}
            steps += [{"name": "comment", "pr": pr["number"], **k}, {"name": "close", "pr": pr["number"], **k}]
            continue
        if T.releases:   # the tag, a draft, each file, then the release: no one sees it before its files are there
            title, _, notes = texts.get("release-notes.md", "").partition("\n")
            t[p["slug"]] = {"tag": feature.removeprefix("release/"), "title": title.removeprefix("# ").strip(), "notes": notes.lstrip("\n")}
            if not title.startswith("# ") or not p.get("assets"):
                raise SystemExit(f"hd card: {p['slug']} needs release-notes.md, its first line `# <the title>`, and the files hd.yaml attaches in evidence/{p['slug']}/assets/")
            played = os.path.join(STATE, "stack", "release-replayed")
            for a in p["assets"]:   # the APK a release attaches is the one that was installed, restarted and installed over itself
                if a["path"].endswith(".apk") and a["sha256"] not in (open(played).read().split() if os.path.exists(played) else ()):
                    raise SystemExit(f"hd card: {os.path.basename(a['path'])} of {p['slug']} has not passed the release replay: land.py {p['slug']} --check")
            if draft := pr and pr["release"]:   # a publish that stopped left its draft: the files go to that one
                k["pr"] = draft
            else:
                steps += [{"name": "tag", "head": p["head"], "tag": t[p["slug"]]["tag"], **k}, {"name": "draft", **k}]
            steps += [*({"name": "asset", **a, **k} for a in p["assets"]), {"name": "release", **k}]
            continue
        x = {"title": texts.get("pr-title.txt", "").strip(), "body": re.sub(r"\ADepends on .*?(?=^## )", "", texts.get("pr-body.md", ""), flags=re.S | re.M), "comment": texts.get("pr-comment.md", "").strip()}
        # what a file says before its first section of what it depends on is of an earlier head: that is written here alone
        done = answered(T.upstream, pr["number"]) if pr else set()
        replies = sorted(n for n in texts if n.startswith("pr-reply-") and n[9:-3] not in done)   # a finding we already answered gets no second reply
        if replies:
            x["comment"] += "\n\n" + "\n\n".join(texts[n].strip() for n in replies)
        t[p["slug"]] = x
        needs, link = p.get("needs", ""), p.get("link", "")
        if needs:
            first = f"Depends on {needs}, which should be merged first."
            x.update(needs=needs, opening=f"{first}\n\n{x['body']}",   # as a new PR opens
                     body="\n\n".join([first, *([link.replace(NUMBER, str(pr["number"]) if pr else NUMBER)] if link else []), x["body"]]))
        pushed = not pr or pr["head"] != p["head"]
        if pr and pushed and not x["comment"]:
            raise SystemExit(f"hd card: {p['slug']} pushes to #{pr['number']} and says nothing there: pr-comment.md in its folder, what this push changes")
        if pushed:
            steps.append({"name": "push", "head": p["head"], "branch": feature, "own": p["own"], **k})
        if not pr:
            steps.append({"name": "pr", "branch": feature, **k})
            if link:
                steps.append({"name": "edit", "pr": None, **k})
        elif (x["title"] and x["title"] != pr["title"]) or (x["body"].strip() and x["body"].strip() != (pr["body"] or "").strip()):
            steps.append({"name": "edit", "pr": pr["number"], **k})
        if pushed or pr["draft"]:
            steps.append({"name": "ci", "head": p["head"], **k})
        if pr and x["comment"]:
            tail.append({"name": "comment", "findings": [n[9:-3] for n in replies], "pr": pr and pr["number"], **k})
        if not pr or pr["draft"]:
            tail.append({"name": "ready", "pr": pr and pr["number"], **k})
    steps += tail   # every PR exists and its CI is green before any comment or ready: sister PRs go out together
    if refusal:
        t["refusal"] = refusal   # a new card names what GitHub refused last time
    digest = hashlib.sha256(json.dumps([steps, t], sort_keys=True).encode()).hexdigest()
    row = db.execute("SELECT id FROM card WHERE feature=? AND head=? AND digest=?", (feature, head, digest)).fetchone()
    if row:
        return row["id"]
    cid = db.execute("INSERT INTO card(feature, head, steps_json, texts_json, digest, at) VALUES (?,?,?,?,?,?)",
                     (feature, head, json.dumps(steps), json.dumps(t), digest, now())).lastrowid
    for n, s in enumerate(steps, 1):
        db.execute("INSERT INTO publish_step(card, n, name) VALUES (?,?,?)", (cid, n, s["name"]))
    return cid


def render(db, c, repos) -> str:
    """The card as `hd` prints it: each act in order with its repo, each exact text, the commands."""
    steps, t = json.loads(c["steps_json"]), json.loads(c["texts_json"])
    first, prs = {}, {s["slug"]: s["pr"] for s in steps if s.get("pr")}
    for s in steps:
        first.setdefault(s["slug"], s)
    targets = [repos[s["repo"]].upstream + (f" release {t[slug]['tag']}" if repos[s["repo"]].releases else f"#{prs[slug]}" if slug in prs else " (new PR)") for slug, s in first.items()]
    out = [f"{c['feature']} @{c['head'][:7]}  " + ", ".join(targets)
           + (f"   (the last publish was refused: {t['refusal']})" if t.get("refusal") else "")]
    for n, s in enumerate(steps, 1):
        x = t[s["slug"]]
        line = {"push": lambda: f"push {s['head'][:7]} → fork {s['branch']}: {s['own']}",
                "pr": lambda: f"open draft PR {s['branch']} → main   ── title ──  {x['title']}\n── body ──\n{x['body'].rstrip()}",
                "edit": lambda: "edit body: the link to its own changes, which it opened without, with its number" if not s["pr"] else f"edit title/body   ── title ──  {x['title']}\n── body ──\n{x['body'].rstrip()}",
                "ci": lambda: "no CI to wait for: the repo has no active workflow (a check that shows at the head all the same is waited for)" if no_workflow(repos[s["repo"]].upstream) else f"CI at {s['head'][:7]}" + (" (a formatting check red only for files that main changed while it ran does not stop it)" if repos[s["repo"]].format else ""),
                "comment": lambda: f"comment   ── text ──\n{x['comment']}",
                "ready": lambda: "ready for review",
                "close": lambda: "close the PR",
                "tag": lambda: f"tag {s['tag']} at {s['head'][:7]}",
                "draft": lambda: f"draft release   ── title ──  {x['title']}\n── notes ──\n{x['notes'].rstrip()}",
                "asset": lambda: f"attach {os.path.basename(s['path'])}   sha256 {s['sha256']}",
                "release": lambda: "publish the release"}[s["name"]]()
        out.append(f"  {n} {repos[s['repo']].upstream}: {line}")
    out.append(f"  yes: ! python3 harness/hd.py approve {c['feature']} {c['head'][:7]}   no: hd hold {c['feature']} \"<why>\"   close: ! python3 harness/hd.py close {c['feature']} \"<why>\"")
    return "\n".join(out)


def approve(db, feature: str, head: str) -> int:
    """The user's approval of the feature's latest card: at head; the caller has refused a held feature."""
    c = db.execute("SELECT * FROM card WHERE feature=? ORDER BY id DESC LIMIT 1", (feature,)).fetchone()
    if not c or not c["head"].startswith(head):
        raise SystemExit(f"hd approve: the latest card of {feature} is at {c['head'][:7] if c else 'none'}, not {head}")
    if db.execute("SELECT 1 FROM approval WHERE card=?", (c["id"],)).fetchone():
        raise SystemExit(f"hd approve: card {c['id']} is already approved")
    db.execute("INSERT INTO approval(card, at) VALUES (?,?)", (c["id"], now()))
    return c["id"]


class Refused(Exception):
    """GitHub refused a write: the approval is spent and a new card names it."""


def publish(db, card_id: int, repos: dict) -> tuple:
    """Each publish_step with done_at NULL, in order, with the card's texts, on its package's repo. ci: wait until every
    check at the head concluded, where the upstream has any; a failure of the package's (moved) → stop, the approval kept: 1. A write
    refused → approval spent, stop: 1. A read not answered (again) → stop: 75; run again, it goes on. Returns (the exit code, 0 only with
    no step left; what happened, one line)."""
    c = db.execute("SELECT * FROM card WHERE id=?", (card_id,)).fetchone()
    steps, t = json.loads(c["steps_json"]), json.loads(c["texts_json"])
    prs = {s["slug"]: s["pr"] for s in steps if s.get("pr")}
    for row in db.execute("SELECT * FROM publish_step WHERE card=? AND done_at IS NOT NULL", (card_id,)):   # resumed: the PRs it opened
        r = json.loads(row["result_json"] or "{}")
        if "pr" in r or "release" in r:
            prs[steps[row["n"] - 1]["slug"]] = r.get("pr") or r["release"]
    left = lambda: "steps left: " + ", ".join(r["name"] for r in db.execute("SELECT name FROM publish_step WHERE card=? AND done_at IS NULL ORDER BY n", (card_id,)))
    try:
        for row in db.execute("SELECT * FROM publish_step WHERE card=? AND done_at IS NULL ORDER BY n", (card_id,)).fetchall():
            s = steps[row["n"] - 1]
            T, x = repos[s["repo"]], t[s["slug"]]
            up, pr = T.upstream, prs.get(s["slug"])
            if s["name"] == "push":
                r = subprocess.run(["git", "-C", T.path, "push", "-q", T.remote, f"{s['head']}:refs/heads/{s['branch']}"], capture_output=True, text=True)
                if r.returncode:
                    raise Refused(f"push {s['head'][:7]} to {s['branch']}: {r.stderr.strip()[-200:]}")
                result = {"pushed": s["head"]}
            elif s["name"] == "pr":
                r = write("POST", f"repos/{up}/pulls", {"title": x["title"], "body": x.get("opening", x["body"]), "draft": True,
                                                        "head": f"{OWNER}:{s['branch']}", "base": "main"})
                prs[s["slug"]] = r["number"]
                result = {"pr": r["number"], "url": r.get("html_url")}
            elif s["name"] == "edit":
                write("PATCH", f"repos/{up}/pulls/{pr}", {"title": x["title"], "body": x["body"].replace(NUMBER, str(pr))})
                result = {"edited": pr}
            elif s["name"] == "ci":
                result = ci(s["head"], T)
                if not result["ok"]:
                    return 1, f"stopped: CI at {s['head'][:7]} failed: {', '.join(result['failed'])}; {left()}"
            elif s["name"] == "comment" and not s["pr"]:   # approved on a card drawn when a new PR still got one
                result = {"skipped": "a new PR gets no comment"}
            elif s["name"] == "comment":
                since = db.execute("SELECT min(at) FROM card WHERE feature=? AND head=?", (c["feature"], c["head"])).fetchone()[0]
                there = again("comments", gh, f"repos/{up}/issues/{pr}/comments?per_page=100&since={since.replace('+00:00', 'Z')}")
                same = lambda text: text.replace("\r\n", "\n").strip() == x["comment"].strip()   # posted by a publish killed before it logged it, or by a card refused after it
                r = next((y for y in there if y["user"]["login"] == OWNER and same(y["body"])), None) or write("POST", f"repos/{up}/issues/{pr}/comments", {"body": x["comment"]})
                result = {"comment": r.get("id")}
            elif s["name"] == "close":
                write("PATCH", f"repos/{up}/pulls/{pr}", {"state": "closed"})
                result = {"closed": pr}
            elif s["name"] == "tag":
                r = subprocess.run(["git", "-C", T.path, "push", "-q", T.remote, f"{s['head']}:refs/tags/{s['tag']}"], capture_output=True, text=True)
                if r.returncode:
                    raise Refused(f"tag {s['tag']} at {s['head'][:7]}: {r.stderr.strip()[-200:]}")
                facts.git(T.path, "update-ref", f"refs/tags/{s['tag']}", s["head"])   # the next release's notes start here
                result = {"tagged": s["head"]}
            elif s["name"] == "draft":
                r = write("POST", f"repos/{up}/releases", {"tag_name": x["tag"], "name": x["title"], "body": x["notes"], "draft": True})
                prs[s["slug"]] = r["id"]
                result = {"release": r["id"]}
            elif s["name"] == "asset":   # the file the card named, byte for byte
                if not os.path.exists(s["path"]) or hashlib.sha256(open(s["path"], "rb").read()).hexdigest() != s["sha256"]:
                    raise Refused(f"{s['path']} is not the file the card named")
                r = subprocess.run(["gh", "release", "upload", x["tag"], s["path"], "-R", up, "--clobber"], capture_output=True, text=True)
                if r.returncode:
                    raise Refused(f"upload {os.path.basename(s['path'])}: {r.stderr.strip()[-200:]}")
                result = {"attached": os.path.basename(s["path"])}
            elif s["name"] == "release":
                out = [facts.numbered(y["tag_name"]) for y in again("releases", gh, f"repos/{up}/releases?per_page=100") if not y["draft"]]
                write("PATCH", f"repos/{up}/releases/{pr}", {"draft": False, "make_latest": "false" if max(out, default=()) > facts.numbered(x["tag"]) else "true"})
                result = {"released": x["tag"]}
            elif s["name"] == "ready":
                p = again("PR", gh, f"repos/{up}/pulls/{pr}")
                if p["draft"]:   # else the user marked it by hand
                    write("POST", "graphql", {"query": "mutation($id: ID!) { markPullRequestReadyForReview(input: {pullRequestId: $id}) { pullRequest { isDraft } } }",
                                              "variables": {"id": p["node_id"]}})
                result = {"ready": pr}
            db.execute("UPDATE publish_step SET done_at=?, result_json=? WHERE card=? AND n=?", (now(), json.dumps(result), card_id, row["n"]))
    except NoAnswer as e:
        return 75, f"stopped: {e}; {left()}: run it again"
    except Refused as e:
        db.execute("UPDATE approval SET spent_at=?, spent_why=? WHERE card=?", (now(), f"refused: {e}", card_id))
        return 1, f"refused: {e}"
    db.execute("UPDATE approval SET spent_at=?, spent_why='published' WHERE card=?", (now(), card_id))
    done = ", ".join(f"{repos[s['repo']].upstream}#{prs.get(s['slug'])}" for s in {s["slug"]: s for s in steps}.values())
    return 0, f"published: {done}"


def ci(head, T) -> dict:
    """Wait until every check at the head has concluded (the PR's checks run upstream); an upstream with no active workflow and no
    check there has none to wait for."""
    while True:
        runs = again("CI", checks, T.upstream, head)
        if not runs and again("workflows", no_workflow, T.upstream):
            print(f"no checks to wait for: {T.upstream} has no active workflow, and none shows at {head[:7]}", flush=True)
            return {"ok": True, "failed": [], "checks": [], "passed_over": {}}
        if runs and all(r["status"] == "completed" for r in runs):
            failed, passed_over = [], {}
            for r in runs:
                if red(r):
                    by_move, saw = moved(T, r)
                    print(f"red: {r['name']}: {saw}", flush=True)   # at once: a later step may stop
                    if by_move:
                        passed_over[r["name"]] = saw
                    else:
                        failed.append(r["name"])
            return {"ok": not failed, "failed": failed, "checks": [r["name"] for r in runs], "passed_over": passed_over}
        wait(30)


def job_log(upstream: str, job: int) -> str | None:
    """A job's log, '' when GitHub has none, None when it did not answer."""
    status, _, body = transport("GET", f"repos/{upstream}/actions/jobs/{job}/logs")
    if status not in (200, 404, 410):
        return no_answer(status, body)
    return body if status == 200 else ""


def moved(T, r) -> tuple:
    """(whether a red check is so only because upstream main moved after the merge it checked was made, what was seen). Upstream's
    formatting job checks each file of that merge that differs from main as it is when the job runs: one that main has rewritten since counts
    as the PR's. GitHub keeps ten of the names, so that none of the package's files is among the rest is asked of the repo's `format`."""
    if not (r["id"] and T.format):
        return False, r["conclusion"]
    said, log = again("annotations", gh, f"repos/{T.upstream}/check-runs/{r['id']}/annotations?per_page=100"), again("job log", job_log, T.upstream, r["id"])
    if not log:
        return False, f"{r['conclusion']}; GitHub did not give what it said"
    said = [a for a in said if a["annotation_level"] == "failure" and a["path"] != ".github"]   # there: the step's exit code
    files, at = {a["path"] for a in said}, re.search(r"\+([0-9a-f]{40}):refs/remotes/pull/\d+/merge\b", log)
    if not (files and at and all(a["message"].startswith("Not formatted") for a in said)):
        return False, r["conclusion"]
    merge, main = at[1], T.base.split("/")[2]
    names = lambda *revs: set(facts.git(T.path, "diff", "--name-only", "--no-renames", *revs).splitlines())
    some = lambda fs: ", ".join(sorted(fs)[:3]) + (f" and {len(fs) - 3} more" if len(fs) > 3 else "")
    try:
        facts.git(T.path, "fetch", "-q", main)
        facts.git(T.path, "fetch", "-q", main, merge)
        base = facts.git(T.path, "rev-parse", f"{merge}^1")
        if ours := files & names(base, merge):
            return False, f"not formatted, and the package's: {some(ours)}"
        if still := files - names(base, T.base):
            return False, f"not formatted, not the package's, and as main had them at {base[:9]}: {some(still)}"
        own = sorted(names("--diff-filter=d", base, merge))
        f = subprocess.run(f"{T.format} {merge} {merge} {shlex.join(own)}", shell=True, cwd=T.path, capture_output=True, text=True, env={**os.environ, "HD_ROOT": ROOT})
        if f.returncode:
            return False, f"it names none of the package's files, and whether they are formatted could not be read: {(f.stdout + f.stderr).strip()[-200:]}"
        if ours := names(merge, f.stdout.split()[-1]):
            return False, f"not formatted, and the package's: {some(ours)}"
    except facts.GitError as e:
        return False, f"{r['conclusion']}; {e}"
    return True, (f"not the package's: it checked {merge[:9]}, a merge into main at {base[:9]}, against a later main, which has changed the files "
                  f"it names since ({some(files)}); the package's own are formatted")


def write(method, url, data):
    status, _, body = transport(method, url, data)
    if status not in (200, 201):
        raise Refused(f"{method} {url}: HTTP {status} {body[:200]}")
    return json.loads(body) if body else {}
