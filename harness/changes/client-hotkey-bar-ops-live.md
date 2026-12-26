---
slug: client-hotkey-bar-ops-live
track: client
priority: P2
deps:
- fork-hotkey-bar-ops
---
# The official Android client's hotkeys reach the live test server

Once fork-hotkey-bar-ops is live (spec evidence/fork-hotkey-bar-ops/accuracy.md), on the repacked official Android client through osrs-devtools-mobile against the live test server: with each action put on a hotkey, a tap (op 1) and, where offered, a long press (op 2) of the hotkey does what the spec's rule names, value and serverValue alike: Toggle run (varp 173, and the character walks one tile a tick, then runs two), Tap-to-drop (varbit 16111), Single tap (varp 170), Ground items (14872; op 2 14869), NPC tags (11518; op 2 14168), Quick-prayers (4103; op 2 Setup opens quickprayer (77) in the mobile frame's prayer panel), Special attack (varp 301, with a special weapon worn), Cure poison (a dose drunk while poisoned, the message without a cure). The settings among them are kept over a relogin. Done when each is shown in evidence/client-hotkey-bar-ops-live/, or a failure is filed on the track that owns it.
