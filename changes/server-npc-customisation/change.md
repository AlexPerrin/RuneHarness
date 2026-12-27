---
track: fork
priority: P2
goal: client-api
---
# NPC body/head customisation is never sent, so the client holds no NpcOverrides

Blocks the client-api probe's NpcOverrides rows (getModelIds, getColorToReplaceWith, getTextureToReplaceWith, useLocalPlayer: 4, unreached in evidence/client-api/api-probe.tsv at 90.3%). The Android host already reads NPC overrides (client-state.md 'Cache, index and config'); they stay null because OpenRune sends no NPC body/head customisation extended info (rsprot's NPC info BodyCustomisation/HeadCustomisation).

Repro: log in the tester anywhere; for every NPC in list_npcs, NPC.getModelOverrides()/getChatheadOverrides() is null. Expected (official): the NPCs whose official server sends body or head customisation (find one from RSProx recordings and the wiki, accuracy skill) carry it in NPC info; minimum to unblock the client: one such NPC, as the official server sends it, in a scene the tester reaches.

## Answered under v9
- OpenRune already sends NPC body customisation (Duke Sucellus gaze, Whisperer souls and pillars, Tormented Demon defenceless; accuracy.md), only inside boss fights, and the Tormented Demons have no spawn. Head customisation is officially sent only as a mirror on Me? in Desert Treasure II. Which scene unblocks the client probe?
  → t

## What v9 found done to mean, from the sources
To be checked against them again and written as scenarios.
- acc-1: At least one NPC in a scene the tester reaches without a cheat carries body customisation in NPC info exactly as the official server sends it for that NPC (accuracy.md 2-4); the client then reads a non-null NPC.getModelOverrides()
- acc-2: Tormented Demon: while defenceless 13600 carries body model 55474 and 13599 model 55475 (one model), also in its add when it enters view defenceless; reset (empty body customisation) in the tick the shield returns, with spotanim 3076 and seq 11392 (rec 552)
- acc-3: Duke Sucellus gaze sends body models [49194, 49193] with seq 10180, then [49194, -1] with seq 10176 (rec 91, 1703, 3285); unchanged by this change
- acc-4: No NPC gets head customisation or a mirror except as recorded: head customisation only with mirror=true, together with body mirror, on Me? 12235/12236 in Desert Treasure II (rec 1703); no invented customisation on any other NPC
- acc-5: Any NPC spawn added comes from the official location (wiki map and the recording's positions, rec 552 for Tormented Demons); spawn tiles not bounded by a source are named unsourced in the PR notes
