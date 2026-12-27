#!/usr/bin/env bash
# Launches OpenRune's osrs-mcp (OSRS Wiki, gameval and decoded-cache lookups; no live-server
# control) over stdio, in Docker so OpenRune's code stays sandboxed: the image osrs-mcp:<tree> (stack/server.py image) of the
# tree the live server runs, its jars, gamevals and cache together, without the server's keys. What a deploy starts, the
# lookups answer from: `osrs-mcp.sh source` prints that tree, and mcp/serve.py starts a session's server again when it changes.
set -euo pipefail
stack=${OSRS_MCP_STACK:-live}
# newest first, stopped ones too: while a deploy runs, the server before it is still there
tree=$(docker ps -a --filter "label=hd.stack=$stack" --format '{{.Label "hd.tree"}}' </dev/null | sed -n 1p)
[ -n "$tree" ] || { echo "osrs-mcp: no server \"$stack\", whose tree the lookups answer from: stack/server.py deploy" >&2; exit 1; }
if [ "${1:-}" = source ]; then echo "$tree"; exit; fi
# The container dies with this client: the server never exits on its own (it awaits cancellation, not stdin's end), so
# its keeper removes it when the client's stdin closes (the client gone however it went) or this shell is signalled.
# The keeper alone makes and removes it, one after the other, so an end that comes while docker is still making the
# container removes it once made; its own process group (set -m) keeps a signal to the client's group off that docker call.
# A client runs one: a start removes its predecessors (labelled with the client's pid: serve.py's parent, MCP_CLIENT).
name=osrs-mcp-$$ client=${MCP_CLIENT:-$PPID}
keep() {
  trap exit TERM; trap 'docker rm -f "$name" >/dev/null 2>&1 || true; kill $(jobs -p) 2>/dev/null || true' EXIT
  docker create --pull never --rm -i --init --name "$name" --label "osrs-mcp.client=$client" "osrs-mcp:$tree" </dev/null >/dev/null
  echo   # made: the server may start
  # a background job's stdin is /dev/null unless it is passed on (<&0); cat's end is the client's stdin closing
  cat <&0 & wait $!
}
trap 'exit 143' TERM INT HUP; trap 'kill $(jobs -p) 2>/dev/null || true; wait' EXIT   # jobs -p: the keeper, its job's first
docker ps -aq --filter "label=osrs-mcp.client=$client" </dev/null | xargs -r docker rm -f >/dev/null 2>&1 || true
set -m
keep <&0 | { read -r _ && exec docker start -ai "$name"; } &
wait $!
