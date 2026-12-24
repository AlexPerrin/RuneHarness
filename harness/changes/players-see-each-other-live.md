---
slug: players-see-each-other-live
track: client
priority: P2
deps:
- fork-players-see-each-other
---
# Two mobiles on the live stack at one tile list each other

Once fork-players-see-each-other is live: two mobiles logged in as distinct accounts at the same tile (e.g. Lumbridge spawn 3221,3218,0) each list the other in devtools list_players; walking one beyond 15 tiles removes it from the other's list. Repro of the defect: run 350, live osrs-openrune:241, APK 53908ce, each listed only itself.
