---
slug: fork-hunter-synth-telegrab-cast-id
track: fork
priority: P2
feature: feat/hunter
deps:
- fork-hunter-cape-teleport-upstream-480
- fork-quest-cs2-ids-above-filestore-stock
- fork-staging-merges-main-242
- h-desktop-runelite-242
---
# Hunter's synth.telegrab_cast = 3006 is under upstream's max base synth id: freshCache refuses it

pr-feat-hunter-fork 74b345920564 fails :or-cache:freshCache twice the same way (state/pr-feat-hunter-fork/build-74b345920564d04f4633c173d02f091c62442fe1-1.log, -2.log): GameValProvider.putMapping: Custom value '3006' for key 'telegrab_cast' in table 'synth' must exceed the current max base ID 12854. Cannot override existing osrs IDs. Fix: in the hunter feature set telegrab_cast to -1 and assign it with tracks/fork/server/gamevals.py assign (as fork-hunter-dbrow-renumber-upstream does for dbrows), update every reference. Done when the package's build passes freshCache.
