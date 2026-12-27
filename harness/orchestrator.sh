#!/bin/bash
# The orchestrator's supervisor: the user runs it once, in their own terminal, and watches the session it runs. A session
# that ended by `hd restart` or a crash is followed by another; the user's own /exit ends the loop.
cd "$(dirname "$(readlink -f "$0")")/.." || exit 1
[ -n "$TMUX" ] || exec tmux new-session -A -s "rune-orchestrator-$(basename "$PWD")" "$PWD/harness/orchestrator.sh"
mkdir -p state; exec 9>state/orchestrator.lock; flock -n 9 || { echo "an orchestrator of this checkout already runs"; exit 1; }
export ENABLE_CLAUDEAI_MCP_SERVERS=false
while :; do
  rm -f state/restart
  # The session and all its agents run stay within 3 GB: past it the kernel ends the largest of them, not the machine. A build has a scope of its own (room.py).
  systemd-run --user --scope -q -p MemoryMax=3G -p MemorySwapMax=0 -p OOMPolicy=continue claude --settings .claude/roles/orchestrator.json --agent orchestrator "begin" 9>&-   # --agent not first: v9's launcher looks for "claude --agent orchestrator" and would take this one for its own
  rc=$?
  [ -e state/restart ] || [ "$rc" -ne 0 ] || break
done
