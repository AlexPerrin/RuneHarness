---
track: fork
priority: P4
goal: server-content
units:
- quest:gertrudescat
---
# Gertrude's Cat 1:1 with the official game

Gertrude's Cat is already implemented on upstream main (content/quest). Make it 1:1 with the official game: play it start to finish on the change's own server and check every stage against the accuracy spec (RSProx recordings and the OSRS wiki page "Gertrude's Cat" with the cache): requirements, dialogue order and options, varps and varbits per stage, items given and taken, anims, spot anims, sounds, messages, cutscenes, the quest journal and the completion scroll and rewards. Fix every divergence found in this change. One change: this quest, nothing else.

## What v9 found done to mean, from the sources
To be checked against them again and written as scenarios.
- acc-1: Start: no requirements; Gertrude's stage-0 dialogue and Yes/No menu verbatim (accuracy.md acc-1); Yes starts the quest (fluffs 0->1), No changes nothing
- acc-2: Gertrude's mid-quest dialogue verbatim per stage: started, paid, Fluffs met, sardine fed (acc-2)
- acc-3: Shilop/Wilough first talk verbatim with both menus; threat message; pay takes exactly 100 coins with 'You give the lad 100 coins.' and sets stage 2; refuse/never-mind branches; under 100 coins takes nothing (acc-3)
- acc-4: The boys' later dialogues verbatim: after paying, and from milk on with the fists message (acc-4)
- acc-5: Doogle leaves: 5 spawns behind Gertrude's house, 100-tick respawn; leaves on raw sardine gives one seasoned sardine with 'You rub the doogle leaves all over the sardines.' (acc-5)
- acc-6: Fluffs Pick-up/Stroke/Talk-to: Hisss!/Ouch! lines per stage verbatim, Miaoww; first pick-up marks Fluffs met; scratch damage and anims as guessed (acc-6)
- acc-7: Milk on Fluffs only at stage 2: Mew!, bucket to empty bucket (bottomless milk bucket accepted), stage 3; refused otherwise with nothing taken (acc-7)
- acc-8: Seasoned sardine on Fluffs only at stage 3: taken, Mew!, stage 4, kitten crate one of six at random fixed per player; raw sardine/other fish refused, nothing taken (acc-8)
- acc-9: Six mewing crates (npc 3499) with Search and random overhead Mew!; search finds Fluffs' kitten only in the player's crate at stage 4 when none held or banked, 'You find a kitten! You carefully place it in your backpack.'; else nothing; full inventory loses nothing (acc-9)
- acc-10: Dropping Fluffs' kitten leaves no obj: the kitten runs back to the crates and must be found again (acc-10)
- acc-11: Kitten on Fluffs at stage 4: kitten taken, both Purr..., both leave, 'Fluffs has run off home with her offsping.', stage 5; Fluffs takes nothing after (acc-11)
- acc-12: Completion dialogue with Gertrude verbatim incl. hug and give messages; reward kitten of random colour, chocolate cake, stew; fluffs = 6 (acc-12)
- acc-13: With Ring of Charos(a) worn the reward kitten's colour is chosen by the player (acc-13)
- acc-14: Completion scroll: quest name, 1 Quest Point, 1,525 Cooking XP exactly, kitten/cake/stew; QP +1; quest list complete (acc-14)
- acc-15: Quest journal text for every stage 0-6 per accuracy.md acc-15 (reconstruction, named unsourced)
- acc-16: After completion Gertrude's kitten flow per recording 3219: menus and lines verbatim with chathead anims; purchase takes 100 coins and gives a follower kitten; short-of-coins and already-raising lines; Kitten op (acc-16)
