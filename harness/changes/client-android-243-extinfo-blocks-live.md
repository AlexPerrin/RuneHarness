---
slug: client-android-243-extinfo-blocks-live
track: client
priority: P2
deps:
- fork-android-rsprot-243-extinfo-blocks
---
# The official Android 243.3 client shows the 10 extended-info blocks the live test server sends

Once fork-android-rsprot-243-extinfo-blocks is live (its Android writers for player freeze, transparency; npc transparency, head_customisation, headicon_customisation, body_customisation, base_animation_set, freeze, combat_level_change, name_change; spec evidence/fork-android-rsprot-243-extinfo-blocks/accuracy.md), on the repacked official 243.3 client through osrs-devtools-mobile against the live test server, find or trigger each block (an NPC that tints, transforms its head or body model, changes name or combat level, changes walk animations; a freeze on a player) and read the client's state of that actor (get_actor, npc_def, list_npcs) after the server sent it, read from tracks/fork/track.sh log live. Done when each block the live content sends is shown applied in evidence/client-android-243-extinfo-blocks-live/ with the client not disconnected, a block no live content sends is named so, or a mis-decode is filed on the fork track.
