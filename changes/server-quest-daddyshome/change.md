---
track: fork
priority: P4
goal: server-content
units:
- quest:miniquest_daddyshome
---
# Daddy's Home 1:1 with the official game

Daddy's Home is already implemented on upstream main (content/quest). Make it 1:1 with the official game: play it start to finish on the change's own server and check every stage against the accuracy spec (RSProx recordings and the OSRS wiki page "Daddy's Home" with the cache): requirements, dialogue order and options, varps and varbits per stage, items given and taken, anims, spot anims, sounds, messages, cutscenes, the quest journal and the completion scroll and rewards. Fix every divergence found in this change. One change: this quest, nothing else.

## What v9 found done to mean, from the sources
To be checked against them again and written as scenarios.
- acc-1: R1: no requirements; journal not-started start line 'talking to Marlo in the Varrock Estate Agent's office.' (RSProx 1702 [974])
- acc-2: R2: Marlo's opener 'Welcome to the Varrock branch of Mahogany Homes...' and the 3-option menu for a player not in Mahogany Homes (RSProx 1702 [1148])
- acc-3: R3: favour dialogue, its 4-option menu and the job answer turning option 3 into 'Tell me where he lives, and I'll do the job.'; chathead anims as recorded (RSProx 1702 [1151]-[1157], transcript)
- acc-4: R4: accepting sets daddyshome_status 0->1 on Marlo's 'Fabulous!...' line; no jingle, message or item (RSProx 1702 [1160])
- acc-5: R5: Marlo at status 1-9 per the transcript ('How are you getting on with helping my dad?')
- acc-6: R6: Yarlo's briefing lines; all seven furniture varbits 0->1 and status 1->2 on 'My boy Marlo sent you?...' (RSProx 1702 [1217])
- acc-7: R7: removing a piece plays seq 3685 and synth 2097/2098, varbit 1->2 a tick later, no message/xp/item; status stays 2 after the last removal (RSProx 1702)
- acc-8: R8: Yarlo during removal: opener, 'What am I supposed to be doing again?' or 'You still need to remove:' with the remaining labels (RSProx 1702 [1281], transcript)
- acc-9: R9: status 2->3 on 'I've finished removing all the old furniture.'; house line, Listen/Skip menu, skip reply; lecture lines per the wiki (RSProx 1702 [1294]-[1300])
- acc-10: R10: build briefing chatnpc/mesboxes with their obj models; status 3->4 on 'Now, I was just getting round...' whichever choice, 4->5 on the 'take three logs' mesbox (RSProx 1702 [1301]-[1307])
- acc-11: R11: building before status 5 gives 'You should get Yarlo to tell you about the furniture he wants, before you try building any.' (RSProx 1702 [1264])
- acc-12: R12: build menu interface 458 with the recorded objs, names, material texts and has-materials flag; no materials: nothing built, no message (RSProx 1702 [1313]-[1496])
- acc-13: R13: building plays seq 3676 (carpet 3683) + synth 938, 'You use a nail.' per nail, materials per piece, xp stool 30, table 87, chair 58, carpet 45, bed 207; status unchanged (RSProx 1702)
- acc-14: R14: crate before status 5: seq 4288 and nothing; at status 5: 3 waxwood logs and the mesbox 'The crate contains that water-repellent waxwood...'; never more than 3 held (RSProx 1702 [1240], [1366])
- acc-15: R15: Varrock sawmill Buy-plank lists 'Waxwood - free' and turns waxwood logs into planks free, status 5->6; Talk-to option and other operators' refusal per the transcript (RSProx 1702 [1436]-[1439])
- acc-16: R16: Yarlo's help menu at status 5-6, five options and answers per the transcript; hammer/saw gift
- acc-17: R17: all built: Yarlo's 'That's everything!...' sets status 6->10; status 10-12 Yarlo lines per the transcript (RSProx 1702 [1501], 73)
- acc-18: R18: Marlo hand-in: player line first, status 10->11 on 'That's wonderful news!...', 2-option menu; unclaimed and other-work lines per the transcript (RSProx 1702 [1552]-[1554])
- acc-19: R19: reward in one tick: status 11->13, 400 Construction xp, crate 24940 and 1,000 coins (or a Rimmington house), mesbox with objs 24940/1003; miniquests_completed_count +1; no scroll, no jingle, no quest points (RSProx 1702 [1558], 73, dbrow 21)
- acc-20: R20: opening the crate removes it and adds the seven recorded supplies, mesbox 'You find a variety of useful Construction supplies.', synth 2655, status 13->14 (RSProx 1702 [1562], 73)
- acc-21: R21: after-quest dialogue, crate replacement and journal entries are named reconstructions that contradict no recorded rule
- acc-22: R22: state only in varbit 10570 (0,1,2,3,4,5,6,10,11,13,14) and furniture varbits 10563-10569 (0-3); no custom var for what the cache holds; logout at any stage resumes consistent
