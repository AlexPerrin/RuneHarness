---
slug: client-mobile-live-spawn-cs2
track: client
priority: P2
deps:
- local-cs2-names-drop-spawn
---
# Mobile plays on the live server whose cache carries the spawn menu's clientscripts

local-cs2-names-drop-spawn (with h-pin-skip-cs2-spawn) packs the spawn pack's clientscripts 10199..10209 into staging's cache, so the live cache the Android client reads carries them (local/skip-cs2-packs used to keep them out for mobile). Done when, once that change is live: the mobile logs in to the live server, its cache update completes with no error_game line and no JS5 refusal, and normal play (inventory, an interface open and close) works; ::spawn on mobile is not required. A crash or refusal files the server blocker with the repro (hd new <slug> --track fork --blocks client-mobile-live-spawn-cs2).
