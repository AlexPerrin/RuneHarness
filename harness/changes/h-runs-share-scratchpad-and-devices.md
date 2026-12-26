---
slug: h-runs-share-scratchpad-and-devices
track: harness
priority: P2
---
# Runs share one scratchpad, so one run's helper script drove another run's emulator

Run 797 reused a dev helper (scratchpad/wield/g.py) that hardcodes emulator-5562 and sent input to run 795's device: logcat cleared, an inventory item used. Every agent of the orchestrator session gets the same scratchpad, so helpers with a serial or port written in them are picked up by other runs (run 757 and 756 also crossed on emulator-5568). Done when a run's helpers cannot reach another run's device: each run works in its own directory for scripts, and the device a command targets comes from the run's own instance (a command naming another run's serial or port is refused), with a test.

## alert 141 fault 797 (×1, first 2026-12-26T00:16:51+00:00)
run 797 (my error) sent input to run 795's mobile emulator-5562 (client-actor-server-tile) at about 00:07-00:08 UTC 2026-12-26: a dev helper script reused from the shared scratchpad (wield/g.py) hardcodes that serial. It ran adb logcat -c (earlier device logcat lost), tapped inventory item 526 (bones; inventory empty after, most likely buried) and may have clicked a side stone. Run 795's agent was messaged to re-take readings from that window; no reply seen. Check that 795's verdict does not rest on them. Mechanism: runs share one scratchpad, and a script talking to the devtools bridge can name any run's serial.
