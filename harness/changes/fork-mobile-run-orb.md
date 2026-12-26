---
slug: fork-mobile-run-orb
track: fork
priority: P2
---
# The mobile gameframe's run orb changes the run mode on the server

Found by run 814 on the live stack (243.3 mobile client, live tree 8b8c5820, commit 31acf661): a tap on the run orb of the mobile gameframe (component.orbs_osm:runbutton, 58785816) flips varp 173 on the client only (value 0, serverValue 1 three seconds later) and the character goes on running, two tiles a tick (evidence/client-actor-server-tile/qa/974cd46/gait.txt). Cause, read from the source: RunModeScript.kt registers component.orbs:runbutton and component.settings_side:runmode, not component.orbs_osm:runbutton nor component.orbs_osm_nomap:runbutton. Done when a tap on the run orb of the mobile gameframe, with the minimap shown and minimised, toggles the run mode on the server: varp 173 is the same on the client and the server and the character walks one tile a tick, then runs again after a second tap.

## The prayer and special attack orbs too
Found by run 826 in the source: QuickPrayerScript registers component.orbs:prayerbutton and CombatTabScript component.orbs:specbutton alone, so on the mobile gameframe the same two orbs of interface.orbs_osm and interface.orbs_osm_nomap (and of interface.orbs_nomap on a desktop with the minimap minimised, with its run orb) reach no handler, as the run orb. fork-hotkey-bar-ops registers the health orb on all four interfaces. Done when each of the run, prayer (ops 1 and 2) and special attack orbs does on those interfaces what it does on interface.orbs.
