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
from store import STATE, now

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
    """The package's PR by its feature's branch, the open one else the latest: a dict, {} when there is none, None unknown."""
    ps = gh(f"repos/{c.repo.upstream}/pulls?head={OWNER}:{c.feature}&state=all")
    if not ps:
        return ps if ps is None else {}
    p = gh(f"repos/{c.repo.upstream}/pulls/{next((p for p in ps if p['state'] == 'open'), ps[0])['number']}")
    return p and {"number": p["number"], "head": p["head"]["sha"], "draft": p["draft"], "title": p["title"], "body": p["body"], "merged_at": p.get("merged_at"), "state": p["state"]}


def comments(upstream: str, number: int) -> list:
    return [x for kind in ("issues", "pulls") for x in gh(f"repos/{upstream}/{kind}/{number}/comments") or []]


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


def package(c, pr) -> dict:
    """A package as the card takes it: its marked head and the texts in its folder."""
    names = [n for n in (os.listdir(c.dir) if os.path.isdir(c.dir) else ()) if n.startswith("pr-") and n.endswith((".md", ".txt"))]
    return {"slug": c.slug, "repo": c.repo.key, "head": facts.tip(c), "pr": pr or None, "texts": {n: c.read(n) for n in names}}


def card(db, feature: str, pkgs: list, repos: dict, refusal: str = "") -> int:
    """One card for the feature's packages (sister PRs, one per repo), each pkg {slug, repo, head, pr, texts}: per
    package push (unless its PR is at its head) → pr (open a draft) | edit (title or body differ) → ci (if pushed or
    draft); then each package's comment (pr-comment.md, then each pr-reply-<id>.md not yet answered) and ready (if new
    or draft). INSERT OR IGNORE the card and its publish_step rows; returns the card id."""
    steps, t, tail, head = [], {}, [], card_head(pkgs)
    for p in pkgs:
        T, pr, texts, k = repos[p["repo"]], p["pr"], p["texts"], {"repo": p["repo"], "slug": p["slug"]}
        x = {"title": texts.get("pr-title.txt", "").strip(), "body": texts.get("pr-body.md", ""), "comment": texts.get("pr-comment.md", "").strip()}
        done = answered(T.upstream, pr["number"]) if pr else set()
        replies = sorted(n for n in texts if n.startswith("pr-reply-") and n[9:-3] not in done)   # a finding we already answered gets no second reply
        if replies:
            x["comment"] += "\n\n" + "\n\n".join(texts[n].strip() for n in replies)
        t[p["slug"]] = x
        pushed = not pr or pr["head"] != p["head"]
        if pushed:
            steps.append({"name": "push", "head": p["head"], "branch": feature, **k})
        if not pr:
            steps.append({"name": "pr", "branch": feature, **k})
        elif (x["title"] and x["title"] != pr["title"]) or (x["body"].strip() and x["body"].strip() != (pr["body"] or "").strip()):
            steps.append({"name": "edit", "pr": pr["number"], **k})
        if pushed or not pr or pr["draft"]:
            steps.append({"name": "ci", "head": p["head"], **k})
        if x["comment"]:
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
    targets = [repos[s["repo"]].upstream + (f"#{prs[slug]}" if slug in prs else " (new PR)") for slug, s in first.items()]
    out = [f"{c['feature']} @{c['head'][:7]}  " + ", ".join(targets)
           + (f"   (the last publish was refused: {t['refusal']})" if t.get("refusal") else "")]
    for n, s in enumerate(steps, 1):
        x = t[s["slug"]]
        line = {"push": lambda: f"push {s['head'][:7]} → fork {s['branch']}",
                "pr": lambda: f"open draft PR {s['branch']} → main   ── title ──  {x['title']}\n── body ──\n{x['body'].rstrip()}",
                "edit": lambda: f"edit title/body   ── title ──  {x['title']}\n── body ──\n{x['body'].rstrip()}",
                "ci": lambda: f"CI at {s['head'][:7]}",
                "comment": lambda: f"comment   ── text ──\n{x['comment']}",
                "ready": lambda: "ready for review"}[s["name"]]()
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


def publish(db, card_id: int, repos: dict) -> str:
    """Each publish_step with done_at NULL, in order, with the card's texts, on its package's repo. ci: wait until every
    check at the head concluded; a failure → stop, the approval kept. A write
    refused → approval spent, stop. A read unknown (quota) → stop with no step done; run again, it goes on. Returns what happened, one line."""
    c = db.execute("SELECT * FROM card WHERE id=?", (card_id,)).fetchone()
    steps, t = json.loads(c["steps_json"]), json.loads(c["texts_json"])
    prs = {s["slug"]: s["pr"] for s in steps if s.get("pr")}
    for row in db.execute("SELECT * FROM publish_step WHERE card=? AND done_at IS NOT NULL", (card_id,)):   # resumed: the PRs it opened
        r = json.loads(row["result_json"] or "{}")
        if "pr" in r:
            prs[steps[row["n"] - 1]["slug"]] = r["pr"]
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
                r = write("POST", f"repos/{up}/pulls", {"title": x["title"], "body": x["body"], "draft": True,
                                                        "head": f"{OWNER}:{s['branch']}", "base": "main"})
                prs[s["slug"]] = r["number"]
                result = {"pr": r["number"], "url": r.get("html_url")}
            elif s["name"] == "edit":
                write("PATCH", f"repos/{up}/pulls/{pr}", {"title": x["title"], "body": x["body"]})
                result = {"edited": pr}
            elif s["name"] == "ci":
                result = ci(s["head"], T)
                if result is None:
                    return "stopped: GitHub did not answer the CI read"
                if not result["ok"]:
                    return f"stopped: CI at {s['head'][:7]} failed: {', '.join(result['failed'])}"
            elif s["name"] == "comment":
                r = write("POST", f"repos/{up}/issues/{pr}/comments", {"body": x["comment"]})
                result = {"comment": r.get("id")}
            elif s["name"] == "ready":
                p = read(f"repos/{up}/pulls/{pr}")
                if p is None:
                    return "stopped: GitHub did not answer the PR read"
                write("POST", "graphql", {"query": "mutation($id: ID!) { markPullRequestReadyForReview(input: {pullRequestId: $id}) { pullRequest { isDraft } } }",
                                          "variables": {"id": p["node_id"]}})
                result = {"ready": pr}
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
