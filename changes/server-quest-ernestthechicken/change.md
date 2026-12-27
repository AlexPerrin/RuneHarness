---
track: fork
priority: P4
goal: server-content
units:
- quest:ernestthechicken
---
# Ernest the Chicken 1:1 with the official game

Ernest the Chicken is already implemented on upstream main (content/quest). Make it 1:1 with the official game: play it start to finish on the change's own server and check every stage against the accuracy spec (RSProx recordings and the OSRS wiki page "Ernest the Chicken" with the cache): requirements, dialogue order and options, varps and varbits per stage, items given and taken, anims, spot anims, sounds, messages, cutscenes, the quest journal and the completion scroll and rewards. Fix every divergence found in this change. One change: this quest, nothing else.

## What v9 found done to mean, from the sources
To be checked against them again and written as scenarios.
- acc-r1: R1 start: Veronica's opener, the two-option menu, start lines verbatim, haunted 1; the refusal 'No, I'm looking for something to kill.' / 'Oooh, you violent person you.'; no requirements
- acc-r2: R2 Veronica at stage 1, stage 2 (the chicken branch) and completed ('green warty guy') verbatim
- acc-r3: R3 Oddenstein's opener and non-quest menu before, during and after the quest, every branch verbatim, the portal machine option after
- acc-r4: R4 finding Ernest: the quest option, both sub-options verbatim, haunted 2 (no player attribute)
- acc-r5: R5 parts report for each of the seven held combinations verbatim in the transcript's part order
- acc-r6: R6 hand-in: lines, the one give message, the three parts removed together, varbit 19655 = 1; a missing part removes nothing
- acc-r7: R7 transformation: three machine messages, spotanim 567 and synth 1564 on the chicken, human Ernest, gendered thanks and the reward lines; anims, ticks and Ernest's stay named unsourced
- acc-r8: R8 reward: haunted 3, completion scroll, 4 quest points, 300 coins, no chicken npc for the completed player; a full inventory loses nothing
- acc-r9: R9 front doors: walk through the clicked leaf, synth 46 on the step, next tick 'The doors slam shut behind you.' and synth 45, no loc change (RSProx 75); locked from inside
- acc-r10: R10 bookcases 155/156: face, next tick 'You've found a secret door!', synth 54 and the one-tick move to x 3096, no loc change (RSProx 75); lever 160 message and walk out
- acc-r11: R11 pressure gauge: poison on fish food, every fountain branch verbatim (unpoisoned search, poisoned food, search after, taken, plain food, other item, water container), 1 damage, gauge only during the quest, piranha state in a varbit
- acc-r12: R12 key: compost heap with a spade, without one and with a bucket verbatim; key only during the quest, kept after; already-have text named unsourced
- acc-r13: R13 rubber tube: closet locked without / opened with the key, tube respawn 100 ticks, skeleton 3565 (level 22, max hit 3, aggressive) attacks on taking the tube
- acc-r14: R14 oil can: the wiki quick-guide lever sequence reaches it, the per-door lever table holds, levers reset on leaving the basement, no Telekinetic Grab, respawn 100 ticks
- acc-r15: R15 spawns: fish food, poison, tube, oil can at their places with 100-tick respawns, spade 80 ticks; Veronica, Oddenstein and the chicken where RSProx and the wiki place them
- acc-r16: R16 journal per stage 0-3 and completed; the post-14-January-2026 text named unsourced
- acc-r17: R17 state only in varp 32 and varbits 19655, 1788-1802 (a custom var only where the cache has none); a logout at each stage resumes consistent
