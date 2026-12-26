---
slug: client-mobile-orbs-live
track: client
priority: P2
deps:
- fork-mobile-run-orb
---
# The official Android client's run, prayer and special attack orbs reach the live test server

Once fork-mobile-run-orb is live (spec evidence/fork-mobile-run-orb/accuracy.md), on the repacked official Android client through osrs-devtools-mobile against the live test server, with the minimap shown (interface.orbs_osm) and minimised (interface.orbs_osm_nomap): a tap on the run orb leaves varp 173 the same on the client and the server (value and serverValue) and the character walks one tile a tick, then runs two after a second tap; a tap on the prayer orb turns the selected quick-prayers on, then off (varbit 4103), and its op 2 Setup opens quickprayer (77) in the mobile frame's prayer panel; a tap on the special attack orb with a special weapon worn sets varp 301 to 1, then 0. Done when each is shown on both interfaces in evidence/client-mobile-orbs-live/, or a failure is filed on the track that owns it.
