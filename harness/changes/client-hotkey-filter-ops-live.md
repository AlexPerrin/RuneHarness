---
slug: client-hotkey-filter-ops-live
track: client
priority: P2
deps:
- fork-hotkey-settings-ops
---
# The official Android client's tile highlight, walk and interactions hotkeys keep the live test server in step

Once fork-hotkey-settings-ops is live (spec evidence/fork-hotkey-settings-ops/accuracy.md, rule 8), on the repacked official Android client through osrs-devtools-mobile against the live test server, with actions 3 (Tile highlights), 4 (Disable walk) and 5 (Disable entity options) put on hotkeys in the settings panel (891): a tap of each hotkey sets its varbit alike on client and server (settings_mobile_tile_highlight_enabled 16112, settings_minimenu_filter_walk 11528, settings_minimenu_filter_entity 11526), op 2 of Tile highlights sets settings_mobile_tile_highlights_hidden, a tap of a disabled walk or interactions hotkey with tile highlights on turns the highlights off too, and after Clear slot of a disabled walk or interactions hotkey (tile highlights off) the player can walk and interact again and still can after a relogin. The panel itself is client-hotkey-settings-ops-live. Done when each is shown in evidence/client-hotkey-filter-ops-live/, or a failure is filed on the track that owns it.
