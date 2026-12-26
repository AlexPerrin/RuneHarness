---
slug: fork-hotkey-bar-ops
track: fork
priority: P2
deps:
- fork-hotkey-settings-ops
---
# The mobile hotkey bar's actions reach the server

Found by run 798 in the code: the five hotkeys (component.osm_hotkeys:hotkey0..4) run clientscript 7423, which changes varbits in the client only; fork-hotkey-settings-ops gives the hotkeys ops 1 and 2 on the server (MobileHotkeyScript, Player.pressHotkey in MobileHotkeys.kt) and handles tile highlights (3), walk (4) and interactions (5), whose filters the removal of a hotkey must end. The other actions of enum 5606 that hold state on the server are not handled: Toggle run (22, a default hotkey: 7557 flips option_run in the client alone, so the server keeps the old run mode), tap-to-drop (1), single tap (2), poison cure (20), quick prayers and their Setup op (21), special attack (23), ground items (24) and NPC tags (25). Fix: each op does on the server what the client's script sets or what the matching orb button does. Done when, on an account of the server, the Toggle run hotkey changes option_run on the client and the server and the run mode, and each other action's state is the same on both, kept over a relogin.
