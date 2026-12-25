#!/bin/bash
# The driver's console: the user's chat, beside the orchestrator's.
cd "$(dirname "$(readlink -f "$0")")/.." || exit 1
[ -n "$TMUX" ] || exec tmux new-session -A -s "rune-driver-$(basename "$PWD")" "$PWD/harness/driver.sh"
ENABLE_CLAUDEAI_MCP_SERVERS=false exec claude --agent driver --settings .claude/roles/driver.json
