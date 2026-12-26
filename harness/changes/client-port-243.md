---
slug: client-port-243
track: client
priority: P2
goal: client-official
deps:
- client-reverse-archive-243
- client-reverse-archive-243-rest
- fork-android-client-mobile-gameframe
- fork-android-rsprot-243-packet-group
- fork-revision-243
---
# The client ships official Android 243.2: base APK pair, native offsets and hosts ported to the 243.2 .so, repack, release 243.2-v<ours>

Goal client-official measured 'official 243.2, released none' (2026-12-12). Port the client from 242.3 to the official 243.2 build: the official base APK pair of 243.2 (base.apk + split_config.arm64_v8a.apk) from the source the client track already uses, the user's Play install (hd ask for the pair naming 243.2; archive it beside ~/osrs-plugins-reverse/242/, never replacing earlier builds); a Ghidra project for its liblibs.hal.system.osclient.so (reverse skill); the native offsets (native/src/game.cpp, script_hooks.cpp, draw_hide.cpp, npc_probe.cpp, friends_probe.cpp, tools/agent.py) and host mappings (AndroidClient.java) for that library, diffed from 242; the repack with OPENRUNE=1 LOCAL_AUTH=1; and the release card 243.2-v<ours> (tracks/client/track.md naming, network QA, the user's yes). Prior instance: client-android-242. Done when the 243.2 build boots, passes check-blocked, its plugins load, it logs in and plays on the revision-243 server from fork-revision-243, and its release card is up.

## The protocol rows the tools leave open are decided live on the 243.3 client
Added by the user's standing word (2026-12-25, watching client-reverse-archive-243-rest run 633): with the near-tie rule, 36 rows of each 243 mapping are open ('near-tie, no distinguishing fact read': FRIENDLIST_DEL / IGNORELIST_DEL, EVENT_MOUSE_MOVE / EVENT_NATIVE_MOUSE_MOVE / CONNECTION_TELEMETRY, the AFFINEDCLANSETTINGS *_FROMCHANNEL family, EXIT_FREECAM, NO_TIMEOUT, ...), twins whose senders read the same statically; protmap/PROCESS.md already plans 'the open rows decided at the live check'. This change is where the 243.3 client first runs against the 243 server, so: for each open row still open in protmap/243.3/hand.tsv, drive its action on the repacked 243.3 client through osrs-devtools-mobile (delete a friend, then an ignore; move the mouse; open and close freecam; ...) against the up, read the opcode the server receives from the track's log, and record the result in hand.tsv with the reason 'live: <action> sent <opcode>' (evidence in evidence/client-port-243/); then run protmap.py all 243.3 and check-module 243.3 on the module fork-revision-243 ships, and any row the live check contradicts in that module is a finding filed on the fork track before this change's release card. Done also when no 243.3 row is open without either a live result or a reason it cannot be driven.

## 243.3: the api-probe crashes the app at Client.getCrossSprites (SIGSEGV fault addr 0x16 in osrsrl-game)
Seen by client-port-243-world-port-offset (run 660) on client/client-port-243 at 1d8ee2b plus its connection() fix (head 99d0312, APK 422cbf34c92c): the 243.3 build logs in on the live revision-243 stack (world 255), but tools/api-probe.sh ends 'the app exited during the probe': logcat rl.ApiProbePlugin's last row is net.runelite.api.Client.getCrossSprites, then 'Fatal signal 11 (SIGSEGV), code 1 (SEGV_MAPERR), fault addr 0x16 in tid (osrsrl-game)'. getCrossSprites calls Native.spriteArray(0) -> game.cpp sprite_array (line ~3237), whose 243.3 globals/offsets are not ported. No api-probe.tsv can be written on 243.3 until it and every later row run, so the criteria probe and state-doc of every 243.3 client change fail. Done when tools/api-probe.sh completes on the 243.3 build with no crash and writes api-probe.tsv.
