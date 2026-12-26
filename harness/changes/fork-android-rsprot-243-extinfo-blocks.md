---
slug: fork-android-rsprot-243-extinfo-blocks
track: fork
priority: P2
deps:
- fork-staging-fullscreen-worldmap-varp-65536
---
# RSProt osrs-243-android writes every extended-info block the 243 client reads

check-module (osrs-plugins-reverse tools/protmap, protmap.py check-module 243.3 <osrs-243-android>) on RSProt android/243 a28df3b5 fails on 10 blocks the official 243.3 client reads (protmap/243.3/extinfo.tsv, named from the client's readers and RSProt's desktop encoders by layout on branch client/client-reverse-archive-243-rest) that the Android writers drop, so a server update of that kind never reaches an Android client: player freeze 0x40000, transparency 0x80000; npc transparency 0x2000, head_customisation 0x400000, headicon_customisation 0x40000, body_customisation 0x8000, base_animation_set 0x20000, freeze 0x20, combat_level_change 0x200, name_change 0x400. The Android Player/NpcAvatarExtendedInfoAndroidWriter writes each at the client's flag, in the client's block order, in the client's transforms (extinfo.tsv; the loop and conditional bodies from the client's readers, 243.3 player 005b5dc0, NPC 00571864). Done when check-module on the module's head reports no extinfo failure.
