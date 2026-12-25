#!/usr/bin/env bash
# The replay criterion (docs/ARCHITECTURE.md §9), run by the gate with cwd = the candidate's files: the candidate's pass
# over a snapshot of the live ledger plans what its base's pass plans (the base: the candidate's merge base with the live
# branch, so only the change's own effect shows), or evidence/<slug>/replay.md explains the difference.
# Deterministic: every input both passes read is frozen once in a work dir before either runs, so the same candidate and
# base over the same snapshot give the same answer, and the moment's load does not hide a change's effect:
#   the ledger   one .backup, brought to rest (no run alive, no job in flight, no stack on the live server, no disk row:
#                the rows that turn a planned step into a wait or nothing for as long as they last), then one copy per
#                side (a pass seeds criteria and migrates: neither side sees the other's writes)
#   definitions  the live checkout's harness/changes and harness/goals, copied once (they move while the gate runs)
#   HD_ROOT      a frozen root holding state/live/token (a track's deploy recipe digests it), the same for both sides
# On a difference the log shows the unified diff of the two plans.
set -euo pipefail
if [ -z "${HD_DB:-}" ]; then   # run by the dev in its worktree before hd submit: the same check on the committed head
  HD_ROOT=$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)"); HD_REPO=$HD_ROOT; HD_DB=$HD_ROOT/state/hd.db
  HD_TCOMMIT=$(git rev-parse HEAD); HD_BASE=refs/heads/main; b=$(git rev-parse --abbrev-ref HEAD); HD_SLUG=${b#harness/}
fi
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
snap=$work/hd.db; base=$work/base; frozen=$work/root; defs=$work/defs
python3 - "$HD_DB" "$snap" <<'EOF'
import sqlite3, sys
src, dst = sqlite3.connect(sys.argv[1]), sqlite3.connect(sys.argv[2])
src.backup(dst)
tables = {r[0] for r in dst.execute("SELECT name FROM sqlite_master WHERE type='table'")}
rest = {"run": "UPDATE run SET ended_at=coalesce(started_at, listed_at), end_kind='console' WHERE ended_at IS NULL",
        "job": "DELETE FROM job WHERE pid IS NOT NULL AND ended_at IS NULL",
        "stack": "UPDATE stack SET live=0",
        "disk": "DELETE FROM disk"}
with dst:
    for t, sql in rest.items():
        if t in tables:
            try:
                dst.execute(sql)
            except sqlite3.OperationalError:   # an older schema without the column: nothing of that moment to clear
                pass
dst.close()
EOF
cp "$snap" "$work/was.db"; cp "$snap" "$work/cand.db"
mkdir -p "$defs" "$frozen/state/live"
for d in changes goals; do [ -d "$HD_ROOT/harness/$d" ] && cp -r "$HD_ROOT/harness/$d" "$defs/$d"; done
[ -d "$HD_ROOT/state/live/token" ] && cp -r "$HD_ROOT/state/live/token" "$frozen/state/live/token"
mb=$(git -C "$HD_REPO" merge-base "$HD_TCOMMIT" "$HD_BASE")
mkdir -p "$base"; git -C "$HD_REPO" archive "$mb" | tar -x -C "$base"
was=$(cd "$base" && HD_ROOT=$frozen python3 harness/hd.py tick --dry-run --offline --db "$work/was.db" --defs "$defs")
cand=$(HD_ROOT=$frozen python3 harness/hd.py tick --dry-run --offline --db "$work/cand.db" --defs "$defs")
if [ "$was" = "$cand" ]; then echo "replay: the candidate plans what its base ${mb:0:7} plans"; exit 0; fi
diff -u --label "base ${mb:0:7}" --label "candidate" <(echo "$was") <(echo "$cand") || true
if [ -s "$HD_ROOT/evidence/$HD_SLUG/replay.md" ]; then echo "replay: differs from its base ${mb:0:7} as explained in evidence/$HD_SLUG/replay.md"; exit 0; fi
echo "replay: the candidate plans differently from its base ${mb:0:7} and evidence/$HD_SLUG/replay.md does not explain it"; exit 1
