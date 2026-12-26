---
slug: h-run-bare-hd-moves-cursor
track: harness
priority: P2
---
# A run's bare hd acts as the orchestrator and moves its event cursor

Run 742 (qa) ran a bare hd: a run's shell resolves to the orchestrator's session, so it ran an acting pass and view() advanced that session's seen_event; events printed to the run may never reach the orchestrator. Done when a run's agent cannot run the view or a pass as the orchestrator (denied by the hook, or served without moving any session's cursor or acting), with a test.

## alert 133 fault 742 (×1, first 2026-12-25T20:13:21+00:00)
qa run 742 (my mistake) ran a bare hd at about 20:10Z on 2026-12-25 with its output discarded: a run's shell resolves to the orchestrator's session, so it ran an acting pass and advanced session 65's seen_event. Possibly never shown to the orchestrator: ended run 743 (fork-android-rsprot-243-packet-group submitted 6fad46a), ended run 744 (fork-android-client-mobile-gameframe submitted 1e85a3d), perhaps ended run 741 (fork-staging-merges-main-d91e50c8d criteria agreed); act on them if not done. No landed, alert or decide event was in that window; the ledger was not edited. Defect: the hook does not deny a bare hd from a run's agent, and view() moves the orchestrator's seen_event for it.
