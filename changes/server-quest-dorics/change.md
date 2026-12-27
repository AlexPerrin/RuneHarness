---
track: fork
priority: P4
goal: server-content
units:
- quest:dorics
---
# Doric's Quest 1:1 with the official game

Doric's Quest is already implemented on upstream main (content/quest). Make it 1:1 with the official game: play it start to finish on the change's own server and check every stage against the accuracy spec (RSProx recordings and the OSRS wiki page "Doric's Quest" with the cache): requirements, dialogue order and options, varps and varbits per stage, items given and taken, anims, spot anims, sounds, messages, cutscenes, the quest journal and the completion scroll and rewards. Fix every divergence found in this change. One change: this quest, nothing else.

## What v9 found done to mean, from the sources
To be checked against them again and written as scenarios.
- acc-1: Doric (npc.doric) starts it; no requirements; 1 quest point; Mining 15 recommended (cache dbrow quest_dorics)
- acc-2: First talk: 'Hello traveller, what brings you to my humble smithy?' then the five options in transcript order, every branch's lines verbatim and ending as Transcript:Doric's Quest
- acc-3: 'Start Doric's Quest?' Yes./No. after the anvils or whetstone line; No. gives the boring-people line and 'That is your choice. Nice to meet you anyway.', quest not started
- acc-4: Accept: 'Yes, I will get you the materials.', Doric's clay/casts line; varp 31 leaves 0; one bronze pickaxe given and never lost on a full inventory
- acc-5: Without all materials: 'Where can I find those?'/'Certainly, I'll be right back!'; the not-good-enough-miner exchange only below base Mining 15
- acc-6: Starting while holding all materials: the coincidence exchange verbatim, 'In fact, in the exact quantities too!' only on exact counts, then the hand-in in the same conversation
- acc-7: Started, materials missing: 'Have you got my materials yet, traveller?' / 'Sorry, I don't have them all yet.' / 'Not to worry, stick at it. Remember, I need 6 clay, 4 copper ore, and 2 iron ore.' then the acc-5 menu
- acc-8: Started, all materials: 'I have everything you need!' / 'Many thanks! Pass them here, please. ...' then the hand-in
- acc-9: Hand-in: 'You hand the clay, copper, and iron to Doric.'; exactly 6 clay, 4 copper ore, 2 iron ore removed, unnoted only, nothing else taken
- acc-10: Completion: varp 31 = 100; exactly 1 QP, 1,300 Mining xp, 180 coins; scroll names Doric's Quest with those rewards and anvil use; jingle; quest list complete
- acc-11: After completion Doric: 'Hello traveller, how is your metalworking coming along?' / 'Not too bad, Doric.' / 'Good, the love of metal is a thing close to my heart.'
- acc-12: Doric's anvil before completion refused with the transcript's 'Hey, who said you could use that?' flow and menus; after completion it smiths normally
- acc-13: Whetstone before completion: 'You should probably ask before using that.' and nothing else
- acc-14: Quest journal: start line names Doric north of Falador; started lists 6 clay, 4 copper ore, 2 iron ore struck when held; completed log; text named unsourced in the PR notes
- acc-15: Progress in varp.doricquest (31) with values 0 / started / 100 sent to the client (quest list, start icon follow it); every unsourced item of accuracy.md named in the PR notes
