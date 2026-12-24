#!/bin/bash
# The orchestrator's supervisor (docs/ARCHITECTURE.md §13): the user runs it once, in their own terminal (a VS Code pane, a
# termux tab) beside harness/driver.sh's, and watches the session it runs. It runs in the tmux session rune-orchestrator,
# attached when it already runs, so a dropped ssh keeps it. Each session loads only what the orchestrator and its runs use
# (.claude/roles/orchestrator.json; no claude.ai connectors); Docker Desktop is started first for the runs' builds and ups.
# The session runs in a user scope so each run's shell can be moved into the run's own scope. A session ends by `hd restart`
# (drained: context limit or a moved definition), by a crash, or by the user's /exit; the ledger says which, and only the user's
# exit stops the loop. The minute timer that runs the pass is started once, from this checkout.
cd "$(dirname "$(readlink -f "$0")")/.." || exit 1
[ -n "$TMUX" ] || exec tmux new-session -A -s rune-orchestrator "$PWD/harness/orchestrator.sh"
pgrep -f "claude --agent orchestrator" >/dev/null && { echo "orchestrator.sh: an orchestrator already runs; stop it first" >&2; read -rp 'enter to close'; exit 1; }
timeout 20 docker info >/dev/null 2>&1 || "/mnt/c/Program Files/Docker/Docker/resources/bin/docker.exe" desktop start ||
  { echo "orchestrator.sh: Docker Desktop did not start" >&2; read -rp 'enter to close'; exit 1; }
export ENABLE_CLAUDEAI_MCP_SERVERS=false
# A timer left by another checkout (the runtime moved) is replaced: its passes would write that checkout's paths.
systemctl --user show -p ExecStart hd-loop.service | grep -qF " $PWD/harness/hd.py tick" ||
  { systemctl --user stop hd-loop.timer hd-loop.service 2>/dev/null; systemctl --user reset-failed hd-loop.service 2>/dev/null; false; } ||
  systemd-run --user --quiet --unit hd-loop --on-calendar='*:*:00' --timer-property=AccuracySec=1s python3 "$PWD/harness/hd.py" tick
n=0
while :; do
  n=$((n + 1)); unit=hd-orchestrator-$$-$n
  systemd-run --user --scope --quiet --collect --unit "$unit" -- claude --agent orchestrator --remote-control orchestrator --settings .claude/roles/orchestrator.json "begin: arm the watch, then run hd and act on every line"
  systemctl --user stop "$unit.scope" 2>/dev/null   # what the session left behind (MCP servers, a watch) ends with it
  python3 harness/hd.py session-ended || break
done
