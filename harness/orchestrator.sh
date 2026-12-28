#!/bin/bash
# The orchestrator's supervisor: the user runs it once, in their own terminal, and watches the session it runs. A session
# that ended by `hd restart` or a crash is followed by another; the user's own /exit ends it. Remote Control: the user follows it from any device.
cd "$(dirname "$(readlink -f "$0")")/.." || exit 1
[ -n "$TMUX" ] || exec tmux new-session -A -s "rune-orchestrator-$(basename "$PWD")" "$PWD/harness/orchestrator.sh"
mkdir -p state; exec 9>state/orchestrator.lock; flock -n 9 || { echo "an orchestrator of this checkout already runs"; exit 1; }
export ENABLE_CLAUDEAI_MCP_SERVERS=false
harness/apart.py true || exit 1   # refused here, not again and again below
rm -f state/restart
harness/apart.py claude --settings .claude/roles/orchestrator.json --agent orchestrator --remote-control Orchestrator "begin" 9>&-   # --agent not first: v9's launcher looks for "claude --agent orchestrator" and would take this one for its own
rc=$?
[ -e state/restart ] || [ "$rc" -ne 0 ] || exit 0
exec "$PWD/harness/orchestrator.sh"   # the script as it is now, not the copy this shell holds
