---
slug: fork-up-javcheck-reset
track: harness
priority: P2
---
# fork track.sh up: javcheck.py on Central's http port gets ConnectionResetError right after the realm restart's 'Server ready in', so the first up fails



## alert 82 fault 400 (×1, first 2026-11-09T19:35:06+00:00)
tracks/fork/track.sh up: javcheck.py on Central's http port got ConnectionResetError right after the realm restart's 'Server ready in' (first up of run 400, 19:11:22 UTC, state/fork-presence-push-not-delivered/failed-up.log); the same up succeeded on retry. ready() returns on the game's ready line before Central's http listener accepts after a docker restart
