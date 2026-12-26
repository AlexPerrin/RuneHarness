---
slug: client-actor-server-tile
track: client
priority: P2
---
# NPC.getWorldLocation on the mobile is the tile the NPC is drawn on, not the server's tile

Seen in run 757 (client-android-243-packet-group-live, build T 41e0a486, official 243.3 client, live server): list_npcs of a walking NPC on the mobile trails a desktop's on the same tile by one or two tiles while indexes and ids agree; standing NPCs agree (evidence/client-android-243-packet-group-live/drops.txt). Cause, read from the source: native/src/game.cpp fills Npc.world_x/world_y from the fine position (+0x1fc/+0x200, written by the per-cycle movement) >> 7. RuneLite's Actor.getWorldLocation is the server-side location, the path head (path x/y +0x3f0/+0x418 on the NPC, the same probe reads them); getLocalLocation is the drawn one. Check the other players' getWorldLocation (AndroidPlayer worldX/worldY) for the same. Done when getWorldLocation of NPCs and players is the path head on the mobile, getLocalLocation stays the drawn position, and list_npcs of walking NPCs equals a desktop's within the same tick.
