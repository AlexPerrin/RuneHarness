---
slug: h-hook-test-run-ended-flaky
track: harness
priority: P2
---
# test_hook's run-survives-session-events test fails intermittently in a gate

Gate 1bd1096a8b82 of h-ship-waits-for-submitted-deps (state/h-ship-waits-for-submitted-deps/gate-1bd1096a8b82.log), second attempt: tests.test_hook test_a_run_started_under_the_live_orchestrator_survives_its_session_events failed (run 1's ended_at was '2026-12-25T18:51:16+00:00', expected None); the first attempt's tests row passed on the same tree, and the head changes ship logic, not session handling. The first attempt's other failure (test_up_fails_on_a_black_scene, 'adb reverse did not map') is the pipefail grep a495e17 fixed. Cause not traced; suspected: the test reads live processes or clock state. Done when the cause is named and the test gives the same result on the same tree, with the fix.

## alert 130 fault gate:1bd1096a8b8213bbe1dbcc5638870d58a2738170:harness-1 (×1, first 2026-12-25T18:56:08+00:00)
gate 1bd1096a8b82 failed twice, differently: client-tools (FAILED (failures=1)) / tests (FAILED (failures=1))
