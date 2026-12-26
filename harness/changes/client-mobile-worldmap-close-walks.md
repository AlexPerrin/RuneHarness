---
slug: client-mobile-worldmap-close-walks
track: client
priority: P2
---
# Closing the world map on the mobile does not walk the player

Seen by client-android-243-mobile-gameframe-live (run 778, candidate cd9dfd3a7431) on the live server (aba1e1314), official Android 243.3 client in the mobile gameframe: tapping the world map's close button (595:38, at canvas 1042,41, over the minimap of orbs_osm 897) closes the map and also walks the player to the minimap tile under the finger. With a real touch: at 3229,3258, adb shell input tap 2330 333 (the orb, 897:50) opens 595 and the player stays; adb shell input tap 2156 85 (the close) closes it and the player walks to 3226,3270, no other input. The same with devtools click_component 38993958 (destination 3232,3245 from 3236,3232). Not settled: whether the client takes the one tap twice (the map's button, then the minimap below once 595 is gone or because nothing blocks the click through), our host's or native input path repeats it, or the server mounts or closes 595 in a way that lets it through; the first step is to say which, and a server cause is filed on the fork track. Repro: tracks/client/track.sh up <slug>, the two taps, get_client_state before and after. Done when closing the map by touch leaves the player where it stood, at three places, and a tap on the minimap with the map closed still walks.
