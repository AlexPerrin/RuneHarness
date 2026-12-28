"""The facts no commit can hold (docs/ARCHITECTURE.md "Where each fact lives"): five tables in state/hd.db."""
import datetime
import os
import sqlite3
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATE = os.environ.get("HD_STATE") or os.path.join(ROOT, "state")

MIGRATIONS = ["""
CREATE TABLE run (
  id INTEGER PRIMARY KEY, change TEXT NOT NULL,
  role TEXT NOT NULL CHECK (role IN ('dev','qa')),
  mode TEXT NOT NULL CHECK (mode IN ('code','criteria','judge','plan')),
  session_pid INTEGER NOT NULL, session_start INTEGER NOT NULL, agent_id TEXT UNIQUE NOT NULL, transcript TEXT,
  started_at TEXT NOT NULL, ended_at TEXT,
  end_kind TEXT CHECK (end_kind IN ('handback','stop','handoff','lost')), record TEXT);
CREATE UNIQUE INDEX run_live ON run(change) WHERE ended_at IS NULL;
CREATE TABLE card (
  id INTEGER PRIMARY KEY, feature TEXT NOT NULL, head TEXT NOT NULL,
  steps_json TEXT NOT NULL, texts_json TEXT NOT NULL, digest TEXT NOT NULL, at TEXT NOT NULL,
  UNIQUE (feature, head, digest));
CREATE TABLE approval (card INTEGER PRIMARY KEY REFERENCES card(id), at TEXT NOT NULL, spent_at TEXT, spent_why TEXT);
CREATE TABLE publish_step (
  card INTEGER NOT NULL REFERENCES card(id), n INTEGER NOT NULL, name TEXT NOT NULL, done_at TEXT, result_json TEXT,
  PRIMARY KEY (card, n));
CREATE TABLE finding (
  comment_id INTEGER PRIMARY KEY, repo TEXT NOT NULL, pr INTEGER NOT NULL,
  triage TEXT NOT NULL CHECK (triage IN ('finding','ask','ack')), change TEXT);
"""]


def now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def connect(path: str = "") -> sqlite3.Connection:
    path = path or os.path.join(STATE, "hd.db")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    db = sqlite3.connect(path, timeout=30, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA journal_mode=WAL")
    if db.execute("PRAGMA user_version").fetchone()[0] < len(MIGRATIONS):
        db.execute("BEGIN IMMEDIATE")   # two first users: the second finds the version already moved
        for n in range(db.execute("PRAGMA user_version").fetchone()[0], len(MIGRATIONS)):
            for sql in MIGRATIONS[n].split(";"):
                if sql.strip():
                    db.execute(sql)
            db.execute(f"PRAGMA user_version={n + 1}")
        db.execute("COMMIT")
    return db


def pid_start(pid: int) -> int:
    """The process's start tick, 0 when it is gone: with the pid it names one process."""
    try:
        with open(f"/proc/{pid}/stat") as f:
            state, *rest = f.read().rsplit(")", 1)[1].split()
            return 0 if state in "ZX" else int(rest[18])   # one that ended, before its parent asked
    except (OSError, IndexError):
        return 0


def live_runs(db) -> list:
    """Runs not ended whose session's process still lives; one whose session is gone is lost, whoever asks."""
    return [r for r in db.execute("SELECT * FROM run WHERE ended_at IS NULL ORDER BY id") if pid_start(r["session_pid"]) == r["session_start"]]


def sweep(owner: int = 0) -> None:
    """stack/sweep.py started, not waited for: a look now, or once that process has ended. What it removes is in state/sweep.log."""
    os.makedirs(STATE, exist_ok=True)
    with open(os.path.join(STATE, "sweep.log"), "a") as log:
        subprocess.Popen([sys.executable, os.environ.get("HD_SWEEP") or os.path.join(ROOT, "stack", "sweep.py"), *([str(owner), str(pid_start(owner))] if owner else [])],
                         cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)


def end_run(db, id: int, kind: str, record: str = None) -> None:
    """The one way a run ends: what it started is being removed from here on."""
    if db.execute("UPDATE run SET ended_at=?, end_kind=?, record=? WHERE id=? AND ended_at IS NULL", (now(), kind, record, id)).rowcount:
        sweep()


def scratch(r) -> str:
    """The run's own folder for its scratch files; stack/sweep.py removes it once the run has ended."""
    path = os.path.join(STATE, "scratch", f"{r['change']}-{r['id']}")
    os.makedirs(path, exist_ok=True)
    return path


def start_run(db, change: str, role: str, mode: str, pid: int, agent: str, transcript: str = "") -> int:
    """The one live run of the change. Runs a dead session left open are ended as lost first."""
    live = {r["id"] for r in live_runs(db)}
    for r in db.execute("SELECT id FROM run WHERE ended_at IS NULL").fetchall():
        if r["id"] not in live:
            end_run(db, r["id"], "lost")
    return db.execute("INSERT INTO run(change, role, mode, session_pid, session_start, agent_id, transcript, started_at) VALUES (?,?,?,?,?,?,?,?)",
                      (change, role, mode, pid, pid_start(pid), agent, transcript, now())).lastrowid
