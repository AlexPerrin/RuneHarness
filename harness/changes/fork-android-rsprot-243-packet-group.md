---
slug: fork-android-rsprot-243-packet-group
track: fork
priority: P2
deps:
- fork-staging-merges-main-d91e50c8d
---
# After a reconnect the Android 243.3 client keeps its stale NPC list and crashes: the osrs-243-android module has no encoder for PACKET_GROUP_START

Seen in run 687 on the live server (fork 98c8671707, RSProt 1.0.0-ALPHA-20261211.94) with the official 243.3 client: ::drop, reconnect resumed, then ghost NPCs (Molly, index 60052, in Lumbridge, which the server never spawned) and an app SIGSEGV after a reconnect in two sessions of three (the third, the capture below, ran out of step for five minutes until its idle logout without crashing): one 52 s after it (a script on a null component, evidence/client-port-243/crash-drop-687.logcat.txt), one playing sequence 16517 on an NPC, past the cache's last id 15318 (crash-probe-687.logcat.txt, crash-probe-687.tombstone.txt).
Observed: RspCycle.flushReconnect sends the first tick as one PacketGroupStart (rebuild, world entity info, player info, NPC info, zones) after npcInfo.onReconnect set the server's NPC count to 0. The client's NPC_INFO reader never got that packet: its first one after the reconnect opens with count 25 while the client still held the 24 NPCs from before the drop (evidence/client-port-243/reconnect-npcinfo-687.txt, 13:43:26.516 and 13:43:30.040), so every later NPC update is read out of step.
Cause, read from the source: AndroidGameMessageEncoderRepository binds no encoder for PacketGroupStart (AndroidGameServerProt declares opcode 4, size 2), and MessageEncoderRepository.getEncoder throws for an unbound class; there is no fallback to the desktop encoder. The server logged nothing. The module on android/243 7dafe0ab (.95) has the same gap. The group also carries WorldEntityInfoV7, which has no Android encoder either (nor have REBUILD_WORLDENTITY_V2, HISCORE_REPLY, SET_WEBSITE_TOKEN), so binding the group alone may still fail in it.
Done when the module encodes PACKET_GROUP_START (p2 length, as the client's packet reader takes it) and every message the server puts in the reconnect group, an unencodable message is logged by the server with its class, the module is published and live, and on the official 243.3 client ::drop five times is followed each time by an NPC_INFO with count 0 (setprop debug.osrsrl.npcprobe 1), an NPC list equal to the server's, and no crash.
