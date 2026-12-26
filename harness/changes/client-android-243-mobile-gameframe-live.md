---
slug: client-android-243-mobile-gameframe-live
track: client
priority: P2
deps:
- fork-android-client-mobile-gameframe
- client-port-243
---
# The official Android 243.3 client plays in the mobile gameframe on the live test server

Once fork-android-client-mobile-gameframe is live (the platform is MOBILE for a login block of client type ANDROID; spec evidence/fork-android-client-mobile-gameframe/accuracy.md), on the repacked official 243.3 client through osrs-devtools-mobile against the live test server: list_interfaces shows 601 (toplevel_osm), not 161, with orbs_osm (897) and osm_hotkeys (892); each side tab opens its panel (combat, stats, journal, inventory, worn, prayer, spellbook, channels, friends, account, logout, settings, emotes, music); the chat toggle collapses the chat and its second op shows the filters, the keyboard button opens the chat input and a typed line is said, an NPC's dialogue and its options draw and answer; a hotkey opens its panel and the master toggle's Customise op opens the hotkey settings; the world map orb opens the map overlay and its minimap op switches orbs_osm and orbs_osm_nomap. Then the layout: the same account set to the Resizable - Modern layout (164) on a desktop (tracks/fork/track.sh live-desktop), logged in on the mobile, logged out, is given 164 again on the desktop. Done when each is shown in evidence/client-android-243-mobile-gameframe-live/, or a failure is filed on the track that owns it.
