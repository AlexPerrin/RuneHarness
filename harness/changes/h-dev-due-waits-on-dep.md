---
slug: h-dev-due-waits-on-dep
track: harness
priority: P2
---
# dev_due spawns a dev on a verdict FAIL whose only remedy is an unlanded dep



## alert 111 fault 565 (×1, first 2026-12-16T03:12:08+00:00)
dev run spawned on a verdict FAIL whose only remedy is dep fork-mesanim-scared-missing (answer 45 option w: wait, then re-judge): the dep is submitted (f6a3ac5) with its gate running but not landed and not yet in this change's candidate (still 8ea2122342b1, the judged tree), so dev_due sees a current, non-outdated FAIL and runs a dev the head cannot satisfy; it should wait until the dep lands (outdated() then re-judges)
