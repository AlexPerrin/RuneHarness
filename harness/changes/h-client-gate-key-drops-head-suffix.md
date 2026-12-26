---
slug: h-client-gate-key-drops-head-suffix
track: harness
priority: P1
---
# The client gate records its result under a key without the head's suffix, so it never finishes

tracks/client/gate/gate.sh gate() passes hd gate the key "$T:client-1", but the pass keys a gate <T>_h<head tree12>:client-1 where the head's tree is not the candidate's (decide.key, 67cb94c). The result lands on a row the pass never reads: client-actor-server-tile's gate 4184e9c89e4b ran green three times (every row ok, job events 'gate ok'), each start counted as no result, and the change stands at 'wait: 3 starts without a result since the harness last shipped'. Done when every track's gate records under the pass's HD_KEY (build-failure path too), with a test; then client-actor-server-tile's gate runs again (hd regate if the ship does not restart it).

## alert 139 attempts gate:4184e9c89e4b0d6678288be9f570ad878a71def3_h9a265af56c05:client-1 (×4, first 2026-12-25T23:22:25+00:00)
×3 docs/progress.md carries the 10 computed metric rows
