---
slug: h-gamevals-check-misses-merged-clash
track: harness
priority: P2
---
# The gamevals check misses an id clash after upstream main is merged into the head

tracks/fork/server/gamevals.py ids() keys entries by (table, id), so once main is merged into a head, main's name overwrites ours in the head's own files and the clash is not reported. Seen by run 800 (dev/server-clan-channels): varp 65454, 65458, 65459 and enum 65468 clashed, the build failed on them and the check listed only varbit 65399. Done when the check reports every id held by two names in the merged tree, with a test.

## alert 143 fault 800 (×1, first 2026-12-26T00:27:29+00:00)
gamevals.py check misses a clash once upstream main is merged into the head: ids() is keyed (table,id), so main's name overwrites ours in the head's own files (varp 65454, 65458, 65459, enum 65468 on dev/server-clan-channels); the build failed on it, the check listed only varbit 65399
