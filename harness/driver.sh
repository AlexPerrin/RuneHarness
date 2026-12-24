#!/bin/bash
# The driver's console (docs/ARCHITECTURE.md §13): the user runs it in their own terminal (a VS Code pane, a termux tab),
# beside harness/orchestrator.sh's. It runs in the tmux session rune-driver, attached when it already runs, so a dropped
# ssh keeps it. The session loads only what the driver uses (.claude/roles/driver.json; no claude.ai connectors).
cd "$(dirname "$(readlink -f "$0")")/.." || exit 1
[ -n "$TMUX" ] || exec tmux new-session -A -s rune-driver "$PWD/harness/driver.sh"
ENABLE_CLAUDEAI_MCP_SERVERS=false exec claude --agent driver --remote-control driver --settings .claude/roles/driver.json
