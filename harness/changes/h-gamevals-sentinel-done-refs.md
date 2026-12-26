---
slug: h-gamevals-sentinel-done-refs
track: harness
priority: P2
---
# gamevals.py: assign skips the 65535 sentinel; check ignores done changes' refs



## alert 120 fault 594 (×1, first 2026-12-25T03:45:38+00:00)
tracks/fork/server/gamevals.py: assign gave clientscript.quest_policy_complete_set 65535 (the ushort -1 sentinel) instead of the next free id above the custom range; and check counts dev refs of done changes (fork-android-rsprot-242-*, fork-staging-merges-main-242/-599c8b7) as open dev heads
