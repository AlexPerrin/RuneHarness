---
slug: h-landed-only-on-moved-ref
track: harness
priority: P2
---
# a head resubmitted while already in staging never gets its landed row, so the pass re-merges it forever

act.tick calls observe.landed only for targets that moved (`targets & moved`). A submission newer than the landed row voids it (Ledger.landed, M1); when its head is already an ancestor of staging, act.stage's merge is 'Already up to date', staging does not move, and no row is written: fork-hunter-synth-telegrab-cast-id 6efa2cf (submitted 05:53:31, landed row 04:36:15, in fork/staging 57c4160b4) logged 'merged' on every pass, 413 events since 2026-11-13, and stays at step 'merge', blocking what waits on it. Fix at the observation: the landed fact follows from the refs and the last submission, moved or not. Done when a test shows a resubmitted head already on staging gets its landed row on the next pass with no ref move and no merged event.
