---
slug: fork-hotkey-settings-ops
track: fork
priority: P2
deps:
- fork-login-tutorial-varp-1000
---
# The mobile client's hotkey settings panel (891) sets the hotkeys

Seen by client-android-243-mobile-gameframe-live (run 756) on the live server (aba1e1314) with the official Android 243.3 client: the master toggle's Customise op opens hotkey_settings_new (891), but nothing in it takes effect: slot3_clear_clickzone (891:44), btn_clear_loadout (891:25) and a row of action_list_container (891:29) were tapped and varbits osm_hotkey_0..4 (11534-11538) stayed 22, 1, 25, 24, 3 on the client and the server (evidence/client-android-243-mobile-gameframe-live/play.txt). The server has no handler for 891's components: MobileHotkeyScript only opens it. So no side tab can be put on a hotkey, and none of the five defaults (Toggle run, Tap-to-drop, NPC tags, Ground items, Tile highlights) opens a panel. With osm_hotkey_2 (11536) set to 6 (the settings list's sixth action, Inventory Tab) in the client alone and the bar redrawn, the hotkey opens the inventory (149), so the client's side works. Repro: tracks/client/track.sh up client-android-243-mobile-gameframe-live; until fork-login-tutorial-varp-1000 is live the hotkeys are hidden (devtools set_var varp 281 = 1000 shows them); widget_op 58458128 Customise; tap the panel. Fix: the panel's ops (the slots' choice and clear, the action list, Make active, Clear loadout, the loadout choice) write varbits osm_hotkey_*, osm_hotkey_loadout1..3_* and osm_hotkey_settings_loadout_viewed as the cache's scripts of 891 expect them. No recording holds a mobile session: the scripts and the wiki are the source. Done when, on an account of the server, choosing Inventory Tab for a cleared slot sets that osm_hotkey_* varbit to its action and it is kept over a relogin.
