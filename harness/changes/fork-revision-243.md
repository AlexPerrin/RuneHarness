---
slug: fork-revision-243
track: fork
priority: P2
goal: client-official
deps:
- filestore-staging-merges-main-309
- h-desktop-runelite-243
---
# Staging serves revision 243: cache and protocol at the official Android 243.2 build's major, RSProt's android module from 243 tables

Goal client-official measured 'official 243.2, released none' (2026-12-12): the latest official OSRS Android build is 243.2, our client ships 242.3 against a revision-242 staging. up refuses a client of another revision, so the server moves first. Move the fork's staging tree to revision 243 (upstream OpenRune main / RSProt protocol osrs-243 where available, the cache at 243) and rebuild our RSProt Android module (osrs-243-android) from the official 243.2 client's tables, derived from the 242 tables by diffing the archived builds (client-protmap-per-revision tooling; prior instance fork-android-rsprot-242, evidence/fork-android-rsprot-242/). Source APKs: the 243.2 base/split pair from the client track's source (ask for it naming 243.2 if absent). Done when a server built from staging at 243 boots and the official Android 243.2 client (client-port-243) logs in and plays on it.
