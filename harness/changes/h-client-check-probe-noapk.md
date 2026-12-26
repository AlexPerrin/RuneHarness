---
slug: h-client-check-probe-noapk
track: harness
priority: P2
---
# check-probe demands a probe rerun for changes the APK never contains

tracks/client/gate/gate.sh check_probe filters the diff between the probed build and HEAD with ^docs/ only, so a change in protmap/ or tools/protmap/ (run 755: merge of main 4f19cfd into client-port-243) forces a mobile probe rerun, though the same file's noapk list says the APK never contains those paths. Done when check_probe filters with noapk, with a test.

## alert 134 fault 755 (×1, first 2026-12-25T21:22:39+00:00)
check-probe (tracks/client/gate/gate.sh) demands a probe rerun when only protmap/ and tools/protmap/ differ between the probed build and HEAD (merge of main 4f19cfd into client-port-243), though the same file's noapk list says the APK never contains them; its diff filter should be $noapk, not ^docs/
