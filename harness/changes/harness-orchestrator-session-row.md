---
slug: harness-orchestrator-session-row
track: harness
priority: P2
---
# No orchestrator session row is alive (last orchestrator row 57 ended 23:53:29 after 7s; rows 58, 59 are drivers), so observe.runs() ends every started run as a console death within seconds (runs 633 and 639 of client-reverse-archive-243-rest) and the pass relists its successor in a loop; the orchestrator's own session must be registered by its SessionStart hook and stay open until its real end.



## alert 122 run-lost client-reverse-archive-243-rest (×3, first 2026-12-25T06:44:08+00:00)
2 runs ended without a record
