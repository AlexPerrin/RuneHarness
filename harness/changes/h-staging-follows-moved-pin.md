---
slug: h-staging-follows-moved-pin
track: harness
priority: P1
---
# staging takes a moved pin only when a head stages, so no candidate carries it

act.stage merges a pin whose fork tip staging lacks only while merging a checked head; hd candidate builds every dev's head on fork/staging as it is. The pin local/skip-cs2-packs moved to fcb452014 (h-pin-skip-cs2-spawn, the spawn skip reverted) on 2026-11-08 and no head has staged since that took it: fork/staging 44681b4eb still has OPENRUNE_SKIP_CS2_PACKS default 'spawn' (or-cache PluginPacks.kt:137), and the candidate of local-cs2-names-drop-spawn (hd candidate --head 3b11cf30c -> tree 1beab862b, staging's own) carries it too, so its done-when (archive 12 groups 10199..10209, ::spawn runs spawn_menu_init) cannot be checked. h-pin-skip-cs2-spawn closed done without staging carrying the pin. Root cause: a pin move is a staging input the pass does not act on by itself. Done when a moved pin reaches fork/staging (and so every candidate and the live deploy) without waiting for an unrelated head, with a test; then local-cs2-names-drop-spawn verifies on a staging that has fcb452014.
