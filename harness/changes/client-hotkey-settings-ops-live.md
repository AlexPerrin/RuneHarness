---
slug: client-hotkey-settings-ops-live
track: client
priority: P2
deps:
- fork-hotkey-settings-ops
---
# The official Android client sets its hotkeys in the hotkey settings panel on the live test server

Once fork-hotkey-settings-ops is live (spec evidence/fork-hotkey-settings-ops/accuracy.md), on the repacked official Android client through osrs-devtools-mobile against the live test server, with no set_var: the master toggle's Customise op opens hotkey_settings_new (891); Clear slot empties a slot; the Inventory Tab row dragged onto it sets its osm_hotkey_* varbit to 6 (value and serverValue) and that hotkey opens the inventory (149); the loadout dropdown, Make active and Clear loadout change the varbits the spec names; the master toggle's Swap-to Loadout and Lock ops set theirs on client and server alike; all are kept over a relogin. Done when each is shown in evidence/client-hotkey-settings-ops-live/, or a failure is filed on the track that owns it.
