---
slug: hook-approve-close-matches-text
track: harness
priority: P2
---
# the approve-close PreToolUse hook denies a Bash command whose text merely contains approve/close words (a python heredoc editing hd.py), blocking runs 422, 460 and the orchestrator



## alert 96 denied 460:approve-close (×1, first 2026-11-11T07:18:32+00:00)
cd /home/alex/osrs-harness/.worktrees/h-asks-recommended-autonomous && python3 - <<'EOF'
p='harness/hd.py'; s=open(p).read()
s=s.replace('''EFFECTS = ("dep", "waive", "accept-difference", "close", "re
