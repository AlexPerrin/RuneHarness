---
slug: client-login-tutorial-varp-live
track: client
priority: P2
deps:
- fork-login-tutorial-varp-1000
---
# The official Android client shows its hotkeys and XP orb after a login on the live test server

Once fork-login-tutorial-varp-1000 is live (a login sends varp.tutorial 281 and varp.tutorial_2 2686 = 1000; spec evidence/fork-login-tutorial-varp-1000/accuracy.md), on the repacked official Android client through osrs-devtools-mobile against the live test server, with no set_var: get_var varp 281 is 1000 (value and serverValue), component.toplevel_osm:hotkeys (601:40, widget 39387176) and orbs_osm's XP button (897:2) are not hidden, a tapped hotkey answers and the master toggle's Customise op opens hotkey_settings_new (891). What the panel's own ops do is fork-hotkey-settings-ops's. Done when each is shown in evidence/client-login-tutorial-varp-live/ at a first login and at a relogin, or a failure is filed on the track that owns it.
