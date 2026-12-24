---
slug: fork-android-rsprot-242-npc-visible-ops
track: fork
priority: P2
---
# The RSProt osrs-242-android NPC extended info writer drops VISIBLE_OPS: hideAllOps has no effect on the Android client

Found in run 538 (client-android-242-play) by static read: ~/src/rsprot-242/protocol/osrs-242/osrs-242-android/.../NpcAvatarExtendedInfoAndroidWriter.kt never writes the VISIBLE_OPS block (its comment: 'Anything else is dropped'), so npc.hideAllOps() (bosses, implings, NPC death: engine/game .../entity/Npc.kt:365, :444-445 at 57c4160b46) leaves every op visible on the official Android 242 client while desktop hides them. The Android flag bit and payload of that block are not in evidence/fork-android-rsprot-242/ext-zone-242.txt: identify them in the 242 .so (re/242) NPC extended-info decoder, write the block, and check live: an NPC whose ops the server hides (e.g. a dying NPC) shows no ops on the mobile, as on the desktop.
