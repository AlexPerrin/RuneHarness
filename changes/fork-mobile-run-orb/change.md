---
track: fork
priority: P2
---
# The mobile gameframe's run orb changes the run mode on the server

Found by run 814 on the live stack (243.3 mobile client, live tree 8b8c5820, commit 31acf661): a tap on the run orb of the mobile gameframe (component.orbs_osm:runbutton, 58785816) flips varp 173 on the client only (value 0, serverValue 1 three seconds later) and the character goes on running, two tiles a tick (evidence/client-actor-server-tile/qa/974cd46/gait.txt). Cause, read from the source: RunModeScript.kt registers component.orbs:runbutton and component.settings_side:runmode, not component.orbs_osm:runbutton nor component.orbs_osm_nomap:runbutton. Done when a tap on the run orb of the mobile gameframe, with the minimap shown and minimised, toggles the run mode on the server: varp 173 is the same on the client and the server and the character walks one tile a tick, then runs again after a second tap.

## The prayer and special attack orbs too
Found by run 826 in the source: QuickPrayerScript registers component.orbs:prayerbutton and CombatTabScript component.orbs:specbutton alone, so on the mobile gameframe the same two orbs of interface.orbs_osm and interface.orbs_osm_nomap (and of interface.orbs_nomap on a desktop with the minimap minimised, with its run orb) reach no handler, as the run orb. fork-hotkey-bar-ops registers the health orb on all four interfaces. Done when each of the run, prayer (ops 1 and 2) and special attack orbs does on those interfaces what it does on interface.orbs.

## What v9 found done to mean, from the sources
To be checked against them again and written as scenarios.
- title: Title and first section (run orb): component.orbs_osm:runbutton and component.orbs_osm_nomap:runbutton are registered as overlay buttons on the same handler as component.orbs:runbutton (read in the diff; no desktop is given these interfaces). In game on the up, the run orb still toggles the run mode on interface.orbs. The taps on the Android client are client-mobile-orbs-live, not this criterion.
- done-when-run: Done when of the first section, as the up can show it: on a desktop with the minimap minimised (world map orb op 4, interface.orbs_nomap open), a press of orbs_nomap:runbutton leaves varp 173 the same on client and server (value = serverValue) and the character walks one tile a tick; a second press and it runs two; the same with the minimap shown.
- done-when-orbs: Section 'The prayer and special attack orbs too': runbutton, prayerbutton (ops 1 and 2 passed on) and specbutton of all three of interface.orbs_nomap, orbs_osm and orbs_osm_nomap are registered on the handler of the same orb of interface.orbs (read in the diff, nine registrations); in game on orbs_nomap each does what it does on interface.orbs in the same session, prayer ops 1 and 2 included.
- acc-1: Run orb op 1 on orbs_nomap: varp option_run (173) takes the other value on the server and move speed follows, as recording 3150; under 1% energy the spam message 'You don't have enough energy left to run!' and varp 173 unchanged, client and server alike.
- acc-2: Prayer orb on orbs_nomap: op 1 turns the selected quick-prayers on (varbit 4103 = 1, the prayers' varbits), again turns them off, as recording 3216; with none selected or no prayer points the message and 4103 = 0 on client and server; op 2 opens quickprayer (77) in the prayer side panel and switches to that tab, as recording 3285.
- acc-3: Special attack orb op 1 on orbs_nomap: with a special weapon worn and enough energy varp sa_attack (301) goes 0 to 1, again back to 0, client and server alike, as recordings 1104 and 3270 (activation) and clientscript 7558 (deactivation).
