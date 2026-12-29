"""The card and the publish (docs/ARCHITECTURE.md "Orchestrator, runs and publish").

The card is the recorded list of acts and exact texts the user approves: one per feature, covering its sister PRs.
The publish executes publish_step rows in order, skipping those done, with the card's texts, never anything re-read
from the live PR or the change's folder.
"""
import hashlib
import json
import os
import re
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
    return int(m.group(1)) if m else 0, {k.strip().lower(): v.strip() for k, _, v in (l.partition(":") for l in lines[1:])}, body


def wait(seconds):
    time.sleep(seconds)


def gh(url: str):
    """GET, conditional on the ETag of the last answer (a 304 costs no quota); None when GitHub did not answer. The cache
    is files under state/gh, deletable at any moment."""
    path = os.path.join(STATE, "gh", hashlib.sha256(url.encode()).hexdigest()[:24] + ".json")
    try:
        kept = json.load(open(path))
    except (OSError, ValueError):
        kept = {}
    status, h, body = transport("GET", url, headers=(f"If-None-Match: {kept['etag']}",) if kept.get("etag") else ())
    if status == 304 and kept:
        return json.loads(kept["body"])
    if status != 200:
        return None
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".new", "w") as f:
        json.dump({"etag": h.get("etag"), "body": body}, f)
    os.replace(path + ".new", path)
    return json.loads(body)


def pr_of(c):
    """The package's PR by its feature's branch, the open one else the latest: a dict, {} when there is none, None unknown.
    Of a repo that takes releases, its release by the tag in release-tag.txt."""
    if c.repo.releases:
        rs, tag = gh(f"repos/{c.repo.upstream}/releases?per_page=100"), c.read("release-tag.txt").strip()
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
    tag = c.read("release-tag.txt").strip()
    m = re.fullmatch(r"(\d+\.\d+)-v(\d+)", tag)
    if not m:
        return f"release-tag.txt is '{tag}': a release is tagged <OSRS build>-v<n>, as 243.3-v1"
    out = [int(x[1]) for r in gh(f"repos/{c.repo.upstream}/releases?per_page=100") or () if not r["draft"] and (x := re.fullmatch(re.escape(m[1]) + r"-v(\d+)", r["tag_name"]))]
    return "" if int(m[2]) == max(out, default=0) + 1 else f"release-tag.txt is {tag}: the next release of build {m[1]} is {m[1]}-v{max(out, default=0) + 1}"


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
    """The latest check run per name at sha plus the commit statuses, as {name, status, conclusion}; None when unknown."""
    runs, st = gh(f"repos/{upstream}/commits/{sha}/check-runs?per_page=100"), gh(f"repos/{upstream}/commits/{sha}/status")
    if runs is None or st is None:
        return None
    out = {}
    for r in runs["check_runs"]:   # newest first
        out.setdefault(r["name"], {"name": r["name"], "status": r["status"], "conclusion": r["conclusion"]})
    for x in st["statuses"]:
        out.setdefault(x["context"], {"name": x["context"], "status": "completed" if x["state"] != "pending" else "in_progress", "conclusion": x["state"]})
    return list(out.values())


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
    held = os.path.join(os.environ.get("HD_EVIDENCE") or os.path.join(ROOT, "evidence"), c.slug, "assets")   # what a release attaches: every file the dev built there
    assets = [{"path": os.path.join(held, n), "sha256": hashlib.sha256(open(os.path.join(held, n), "rb").read()).hexdigest()} for n in sorted(os.listdir(held))] if os.path.isdir(held) else []
    return {"slug": c.slug, "repo": c.repo.key, "head": facts.tip(c), "pr": pr or None, "texts": {n: c.read(n) for n in names}, "assets": assets}


NUMBER = "<its number>"   # in a new PR's link until it is open


def own(c, on: list, needs: str = "") -> dict:
    """What of a package's branch is its own, not of the PRs it builds on (`on`: facts.beneath), as the card counts it (own); and while
    it builds on open ones (`needs`: facts.depends) the two paragraphs that open its body: why it is a draft (first), and, where the
    diff shows their changes too, a link to its own (link)."""
    head, ats = facts.tip(c), [at for _, at in on]
    base = facts.joint(c.repo, head, *ats) or facts.told_from(c.repo, head, *ats)
    commits = int(facts.git(c.repo.path, "rev-list", "--count", "--no-merges", *facts.own_commits(c, on)))
    files = len(facts.git(c.repo.path, "diff", "--name-only", "--no-renames", base, head).splitlines())
    count = f"{commits} commit{'s' * (commits != 1)} and {files} file{'s' * (files != 1)}"
    out = {"own": f"{count} of its own"}
    if needs:
        out |= {"needs": needs, "first": f"Depends on {needs}, so this stays a draft until {'those are' if ',' in needs else 'that is'} merged.", "link": ""}
        if facts.unmerged(on):
            out["link"] = (f"[Only this PR's changes](https://github.com/{c.repo.upstream}/pull/{NUMBER}/files/{base}..{head}): {count}. The rest of the diff is from "
                           "the open PRs this builds on. Once they are merged I will merge `main` in, which leaves only these changes, and mark this ready.")
    return out


def card(db, feature: str, pkgs: list, repos: dict, refusal: str = "") -> int:
    """One card for the feature's packages (sister PRs, one per repo), each pkg {slug, repo, head, pr, texts}: per
    package push (unless its PR is at its head) → pr (open a draft) | edit (title or body differ) → ci (if pushed or
    draft); then each package's comment (pr-comment.md, then each pr-reply-<id>.md not yet answered) and ready (if new
    or draft). One that builds on an open PR (own) ends a draft: no ready, and its body opens with the reason and the link to its own
    changes, which takes an edit once a new PR has its number. A replaced one: its comment, then its close. INSERT OR IGNORE the card and its publish_step rows; returns the card id."""
    steps, t, tail, head = [], {}, [], card_head(pkgs)
    for p in pkgs:
        T, pr, texts, k = repos[p["repo"]], p["pr"], p.get("texts", {}), {"repo": p["repo"], "slug": p["slug"]}
        if "closing" in p:
            t[p["slug"]] = {"comment": p["closing"]}
            steps += [{"name": "comment", "pr": pr["number"], **k}, {"name": "close", "pr": pr["number"], **k}]
            continue
        if T.releases:   # the tag, a draft, each file, then the release: no one sees it before its files are there
            t[p["slug"]] = {"tag": texts.get("release-tag.txt", "").strip(), "title": texts.get("release-title.txt", "").strip(), "notes": texts.get("release-notes.md", "")}
            if not t[p["slug"]]["tag"] or not p.get("assets"):
                raise SystemExit(f"hd card: {p['slug']} needs release-tag.txt and the files to attach in evidence/{p['slug']}/assets/")
            played = os.path.join(os.environ.get("HD_STACK") or os.path.join(ROOT, "state", "stack"), "release-replayed")
            for a in p["assets"]:   # the APK a release attaches is the one that was installed, restarted and installed over itself
                if a["path"].endswith(".apk") and a["sha256"] not in (open(played).read().split() if os.path.exists(played) else ()):
                    raise SystemExit(f"hd card: {os.path.basename(a['path'])} of {p['slug']} has not passed the release replay: in its tree, ./check --release then stack/client_replay.py <server> --release")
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
            x.update(needs=needs, opening=f"{p['first']}\n\n{x['body']}",   # as a new PR opens
                     body="\n\n".join([p["first"], *([link.replace(NUMBER, str(pr["number"]) if pr else NUMBER)] if link else []), x["body"]]))
        pushed = not pr or pr["head"] != p["head"]
        if pushed:
            steps.append({"name": "push", "head": p["head"], "branch": feature, "own": p["own"], **k})
        if not pr:
            steps.append({"name": "pr", "branch": feature, **k})
            if link:
                steps.append({"name": "edit", "pr": None, **k})
        elif (x["title"] and x["title"] != pr["title"]) or (x["body"].strip() and x["body"].strip() != (pr["body"] or "").strip()):
            steps.append({"name": "edit", "pr": pr["number"], **k})
        if pushed or not pr or (pr["draft"] and not needs):
            steps.append({"name": "ci", "head": p["head"], **k})
        if x["comment"]:
            tail.append({"name": "comment", "findings": [n[9:-3] for n in replies], "pr": pr and pr["number"], **k})
        if needs:
            if pr and not pr["draft"]:
                tail.append({"name": "unready", "pr": pr["number"], **k})
        elif not pr or pr["draft"]:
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
                "ci": lambda: f"CI at {s['head'][:7]}",
                "comment": lambda: f"comment   ── text ──\n{x['comment']}",
                "ready": lambda: "ready for review",
                "unready": lambda: "back to a draft",
                "close": lambda: "close the PR",
                "tag": lambda: f"tag {s['tag']} at {s['head'][:7]}",
                "draft": lambda: f"draft release   ── title ──  {x['title']}\n── notes ──\n{x['notes'].rstrip()}",
                "asset": lambda: f"attach {os.path.basename(s['path'])}   sha256 {s['sha256']}",
                "release": lambda: "publish the release"}[s["name"]]()
        out.append(f"  {n} {repos[s['repo']].upstream}: {line}")
    out += [f"  {repos[s['repo']].upstream}{'#' + str(prs[slug]) if slug in prs else ''} stays a draft until the merge of {t[slug]['needs']}: this card does not mark it ready" for slug, s in first.items() if t[slug].get("needs")]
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


def publish(db, card_id: int, repos: dict) -> str:
    """Each publish_step with done_at NULL, in order, with the card's texts, on its package's repo. ci: wait until every
    check at the head concluded; a failure → stop, the approval kept. A write
    refused → approval spent, stop. A read unknown (quota) → stop with no step done; run again, it goes on. Returns what happened, one line."""
    c = db.execute("SELECT * FROM card WHERE id=?", (card_id,)).fetchone()
    steps, t = json.loads(c["steps_json"]), json.loads(c["texts_json"])
    prs = {s["slug"]: s["pr"] for s in steps if s.get("pr")}
    for row in db.execute("SELECT * FROM publish_step WHERE card=? AND done_at IS NOT NULL", (card_id,)):   # resumed: the PRs it opened
        r = json.loads(row["result_json"] or "{}")
        if "pr" in r or "release" in r:
            prs[steps[row["n"] - 1]["slug"]] = r.get("pr") or r["release"]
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
                if result is None:
                    return "stopped: GitHub did not answer the CI read"
                if not result["ok"]:
                    return f"stopped: CI at {s['head'][:7]} failed: {', '.join(result['failed'])}"
            elif s["name"] == "comment":
                since = db.execute("SELECT min(at) FROM card WHERE feature=? AND head=?", (c["feature"], c["head"])).fetchone()[0]
                there = read(f"repos/{up}/issues/{pr}/comments?per_page=100&since={since.replace('+00:00', 'Z')}")
                if there is None:
                    return "stopped: GitHub did not answer the comments read"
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
                write("PATCH", f"repos/{up}/releases/{pr}", {"draft": False})
                result = {"released": x["tag"]}
            elif s["name"] in ("ready", "unready"):
                p = read(f"repos/{up}/pulls/{pr}")
                if p is None:
                    return "stopped: GitHub did not answer the PR read"
                act = {"ready": "markPullRequestReadyForReview", "unready": "convertPullRequestToDraft"}[s["name"]]
                write("POST", "graphql", {"query": f"mutation($id: ID!) {{ {act}(input: {{pullRequestId: $id}}) {{ pullRequest {{ isDraft }} }} }}",
                                          "variables": {"id": p["node_id"]}})
                result = {s["name"]: pr}
            db.execute("UPDATE publish_step SET done_at=?, result_json=? WHERE card=? AND n=?", (now(), json.dumps(result), card_id, row["n"]))
    except Refused as e:
        db.execute("UPDATE approval SET spent_at=?, spent_why=? WHERE card=?", (now(), f"refused: {e}", card_id))
        return f"refused: {e}"
    db.execute("UPDATE approval SET spent_at=?, spent_why='published' WHERE card=?", (now(), card_id))
    done = ", ".join(f"{repos[s['repo']].upstream}#{prs.get(s['slug'])}" for s in {s["slug"]: s for s in steps}.values())
    return f"published: {done}"


def ci(head, T) -> dict | None:
    """Wait until every check at the head has concluded (the PR's checks run upstream); None when GitHub cannot be read."""
    while True:
        runs = checks(T.upstream, head)
        if runs is None:
            return None
        if runs and all(r["status"] == "completed" for r in runs):
            failed = [r["name"] for r in runs if r["conclusion"] not in ("success", "skipped", "neutral")]
            return {"ok": not failed, "failed": failed, "checks": [r["name"] for r in runs]}
        wait(30)


def read(url):
    """A read; None when GitHub did not answer it (a refusal is only for writes)."""
    status, _, body = transport("GET", url)
    return json.loads(body) if status == 200 else None


def write(method, url, data):
    status, _, body = transport(method, url, data)
    if status not in (200, 201):
        raise Refused(f"{method} {url}: HTTP {status} {body[:200]}")
    return json.loads(body) if body else {}
