---
slug: client-android-243-fallback-codecs-live
track: client
priority: P2
deps:
- fork-android-rsprot-243-fallback-codecs
---
# The official Android 243.3 client's TELEPORT, EXAMINE_LOC, SET_HEADING, OPPLAYERT_V2 and EVENT_NATIVE_MOUSE_CLICK_V2 act right on the live test server

Once fork-android-rsprot-243-fallback-codecs is live (its Android decoders for c2s 12, 13, 40, 43, 63; spec evidence/fork-android-rsprot-243-fallback-codecs/accuracy.md), drive each on the repacked official 243.3 client through osrs-devtools-mobile against the live test server and read what the server did from tracks/fork/track.sh log live: examine a loc (the server answers that loc's examine), turn a boat's heading (SET_HEADING value as sent, 0..15), ::tele as an administrator account of the change (the coord and level arrive as typed), a spell on another player (OPPLAYERT_V2 targets that player with that spell component), a native mouse click (EVENT_NATIVE_MOUSE_CLICK_V2 x, y and button as clicked). Done when each of the five is shown acting on its decoded values in evidence/client-android-243-fallback-codecs-live/, or a mis-decode is filed on the fork track.
