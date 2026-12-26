---
slug: h-gate-ci-dispatch-refused
track: harness
priority: P2
---
# gate-ci waits forever when GitHub refuses the workflow dispatch

Gate server-world-switcher 65e8a5cdd596 (job started 2026-12-25T05:56:34Z) is still in tracks/fork/gate/gate.sh gate_ci: the sha it pushed to gate/server-world-switcher (5fa9ab02b) has 0 CI runs, and dispatching by hand answers 'HTTP 422: Actions has been disabled for this repository' (AlexPerrin/OpenRune-Server). gate_ci adds a workflow to ran only when gh workflow run succeeds, so a refusal is retried every 30 s with no end and nothing surfaces (the output is held by hd gate until exit). Done when a dispatch GitHub refuses for a cause outside the tree ends the row with no result (exit 75) or otherwise surfaces that cause at once, with a test.
