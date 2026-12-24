#!/bin/bash
# The user's one command (docs/ARCHITECTURE.md §13): the tmux session `rune` with the two panes, the orchestrator's
# (harness/orchestrator.sh) and the driver's (the user's console), each started if missing; then attaches, from any
# terminal or ssh. Docker Desktop on the Windows host is started first: builds, ups and osrs-mcp need its engine.
cd "$(dirname "$(readlink -f "$0")")/.." || exit 1
DOCKER_EXE="/mnt/c/Program Files/Docker/Docker/resources/bin/docker.exe"
timeout 20 docker info >/dev/null 2>&1 || "$DOCKER_EXE" desktop start || { echo "start.sh: Docker Desktop did not start" >&2; exit 1; }
panes() { tmux list-panes -s -t rune -F '#{pane_start_command}' 2>/dev/null; }
if ! panes | grep -q orchestrator.sh; then
  # one orchestrator only: another one (outside this session) would drive the same ledger
  pgrep -f "claude --agent orchestrator" >/dev/null && { echo "start.sh: an orchestrator runs outside tmux session rune; stop it first" >&2; exit 1; }
  if tmux has-session -t rune 2>/dev/null; then tmux split-window -h -b -t rune -c "$PWD" harness/orchestrator.sh
  else tmux new-session -d -s rune -x 240 -y 60 -c "$PWD" harness/orchestrator.sh; fi
fi
panes | grep -q "agent driver" || tmux split-window -h -t rune -c "$PWD" "claude --agent driver --remote-control driver"
[ -n "$TMUX" ] && exec tmux switch-client -t rune
exec tmux attach -t rune
