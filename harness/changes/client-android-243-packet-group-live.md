---
slug: client-android-243-packet-group-live
track: client
priority: P2
deps:
- fork-android-rsprot-243-packet-group
---
# The official Android 243.3 client keeps the server's NPC list and does not crash after a reconnect on the live test server

Once fork-android-rsprot-243-packet-group is live (its Android encoders for PACKET_GROUP_START and every message of the reconnect group; spec evidence/fork-android-rsprot-243-packet-group/accuracy.md), on the repacked official 243.3 client through osrs-devtools-mobile against the live test server, with setprop debug.osrsrl.npcprobe 1 before the app starts: type ::drop five times in one session, standing among NPCs (Lumbridge), each after the last reconnect resumed. Before the change the client's first NPC_INFO after a reconnect opened with count 25 over its 24 stale NPCs (evidence/client-port-243/reconnect-npcinfo-687.txt), ghost NPCs stayed and the app crashed within a minute (crash-drop-687.logcat.txt, crash-probe-687.logcat.txt). Done when each of the five drops is followed in the logcat by an NPC_INFO with count 0 (npcprobe), then an NPC list (list_npcs) equal to the server's, read as a desktop's list_npcs on the same tile (tracks/fork/track.sh live-desktop), the app runs on for at least five minutes after the last drop with the same pid and no fatal signal, tracks/fork/track.sh log live shows no unencodable message for the session, and the logcat and both lists are in evidence/client-android-243-packet-group-live/; or a mis-decode is filed on the fork track.
