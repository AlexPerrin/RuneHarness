---
slug: client-port-243
track: client
priority: P2
goal: client-official
deps:
- fork-revision-243
---
# The client ships official Android 243.2: base APK pair, native offsets and hosts ported to the 243.2 .so, repack, release 243.2-v<ours>

Goal client-official measured 'official 243.2, released none' (2026-12-12). Port the client from 242.3 to the official 243.2 build: the official base APK pair of 243.2 (base.apk + split_config.arm64_v8a.apk) from the source the client track already uses, the user's Play install (hd ask for the pair naming 243.2; archive it beside ~/osrs-plugins-reverse/242/, never replacing earlier builds); a Ghidra project for its liblibs.hal.system.osclient.so (reverse skill); the native offsets (native/src/game.cpp, script_hooks.cpp, draw_hide.cpp, npc_probe.cpp, friends_probe.cpp, tools/agent.py) and host mappings (AndroidClient.java) for that library, diffed from 242; the repack with OPENRUNE=1 LOCAL_AUTH=1; and the release card 243.2-v<ours> (tracks/client/track.md naming, network QA, the user's yes). Prior instance: client-android-242. Done when the 243.2 build boots, passes check-blocked, its plugins load, it logs in and plays on the revision-243 server from fork-revision-243, and its release card is up.
