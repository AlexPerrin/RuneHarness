---
slug: client-android-242-npc-hidden-ops
track: client
priority: P2
deps:
- fork-android-rsprot-242-npc-visible-ops
---
# The official Android 242 client shows no ops on an NPC whose ops the server hides

Live proof of fork-android-rsprot-242-npc-visible-ops (its own up has no mobile). With that change live on the test server and the client-android-242 build (OPENRUNE=1 LOCAL_AUTH=1) on a mobile: an NPC killed by the mobile's player (or seen dying) shows no right-click/long-press ops from the tick its death sequence starts, as a desktop on the same server shows at once (RSProx 1034: enabled_ops opflags=0b00000 with the death sequence); the respawned NPC shows its ops again; an NPC already with hidden ops when it comes into view shows none; every other NPC extended-info block (headbars, say, sequence, face, hitmarks, transformation) still draws. Read through osrs-devtools-mobile (get_npc_menu, list_npcs) beside osrs-devtools-desktop; a mismatch files a fork change on the RSProt Android module.
