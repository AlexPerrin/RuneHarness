---
slug: client-android-242-play
track: client
priority: P2
deps:
- fork-android-rsprot-242
- fork-staging-merges-main-242
- client-android-242
---
# The official Android 242 client logs in and plays on the 242 test server through the 242 RSProt Android tables

Live proof of fork-android-rsprot-242 (criteria run 440; its own up runs staging at 241, so none of this is checkable there). With fork-staging-merges-main-242 live (RSProt 1.0.0-ALPHA-20261106.100, osrs-242-android from evidence/fork-android-rsprot-242/rsprot.patch) and the client-android-242 build (OPENRUNE=1 LOCAL_AUTH=1, 242 APKs) on a mobile: it logs in by token, loads the map, walks, opens and uses interfaces, talks to an NPC, sees other players and NPCs with extended info (appearance, hits, face, chat), sees zone updates (locs, objs, projectiles), and the server log shows no unknown opcode or decode error. Each reconstruction named in evidence/fork-android-rsprot-242/handoff.md (zone SCRIPTEDPROJ_ADD/CHANGE and MAP_PROJANIM roles, OBJ_CUSTOMISE V1, PROJANIM_SPECIFIC_V4, the world entity add record's two bytes, face payloads, autotyper 0xFF, WORLDENTITY ext encoders) is exercised and draws as the official client does; a mismatch files a fork change on the RSProt Android module.
