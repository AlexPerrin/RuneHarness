---
slug: fork-varp6240-npc-op-varbits
track: fork
priority: P2
deps:
- filestore-309-compiles-cs2-242
- filestore-up-staging-dev-or2
- fork-mesanim-scared-missing
- fork-staging-gamevals-renumber-8e0825e
- fork-staging-merges-main-599c8b7
---
# Hans' Age and the Doomsayer's Toggle-warnings ops never show: the server never sets varbits 16792 and 16791 (varp 6240 bits 24, 23)

Run 538 (client-android-242-play): the live cache (osrs-openrune /app/.data/cache/LIVE, archive 2 group 9) gives Doomsayer 6773 and Hans 3105 a conditional op override (NpcType opcode 252) blanking op index 2 (Toggle-warnings, Age) while varbit 16791 / 16792 (varp 6240 bits 23 / 24) is 0; the official Android 242 client resolves it and shows only Talk-to for both (its real menu, evidence/client-android-242-play/play-242.txt); nothing at 57c4160b46 sets those varbits. Find the official value and when it is set (RSProx recordings and the wiki first), set it as official does, and check live that both ops show on the mobile.
