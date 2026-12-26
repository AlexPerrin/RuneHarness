---
slug: fork-android-rsprot-243-fallback-codecs
track: fork
priority: P2
---
# The RSProt osrs-243-android module lacks 5 client decoders whose desktop fallback reads another layout: TELEPORT, EXAMINE_LOC, SET_HEADING, OPPLAYERT_V2, EVENT_NATIVE_MOUSE_CLICK_V2

Found in run 642 (client-reverse-archive-243-rest) by protmap check-module, which now checks the codec the server actually uses (the Android module's, else RSProt's desktop codec it falls back to). On fork-revision-243's shipped module (~/src/rsprot android/243 a28df3b5, published 1.0.0-ALPHA-20261211.94) these c2s prots have no Android decoder, and the desktop decoder the server falls back to reads a layout the official Android 243.3 client does not send (client order from protmap/243.3/mapping.tsv, the senders' writes):
- c2s 12 TELEPORT: desktop TeleportDecoder p2Alt3 p2Alt1 p4 p1, client p1Alt3 p2Alt1 p4 p2
- c2s 13 EXAMINE_LOC: desktop ExamineLocDecoder p2Alt1, client p2
- c2s 40 SET_HEADING: desktop SetHeadingDecoder p1Alt3, client p1
- c2s 43 OPPLAYERT_V2: desktop OpPlayerTV2Decoder p2 p4 p2Alt1 p2Alt3 p1Alt3, client p1Alt1 p2Alt2 p2Alt3 p4Alt2 p2
- c2s 63 EVENT_NATIVE_MOUSE_CLICK_V2: desktop EventNativeMouseClickV2Decoder p2Alt1 p2Alt2 p1Alt1 p2Alt2, client p1Alt1 p2 p2Alt1 p2Alt2
Each value is mis-decoded on the server (examine of a loc, heading, ::tele-style teleport, spell-on-player, native mouse clicks). Add Android decoders in the client's order and transforms (each field's role from the client's sender: the reverse skill, protmap.py explain 243.3 c2s <op>; the generated module protmap/243.3/module of the client repo already carries 13 and 40), publish the module, and show protmap.py check-module 243.3 <module> green with none of the 5 falling back. Evidence: evidence/client-reverse-archive-243-rest/check-module-243.3-rsprot-a28df3b5.txt.
