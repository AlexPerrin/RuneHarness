---
name: accuracy
description: "A server feature against the official game: its criteria written from RSProx recordings and the wiki before any code, and behaviour checked against them (the dev before `hd ready`; a judge for a judged row)."
---
# Accuracy (judgment; the facts come from scripts and tools)

## Sources, in order
1. RSProx recordings and the OSRS wiki together (with the cache and Mod posts). Disagreement: cite both, follow the newer.
2. LostCity and other reference implementations: evidence for a guess, never a source; "per LostCity <file>" in the spec.
3. The RuneLite plugins that read the mechanic.
Facts: `grep -liE <packet|text>` over the recordings and `grep -lF` over the clientscripts, in the folders `tracks/fork/track.md` names (Work); `osrs-mcp` (`wiki_page`,
`wiki_search`, `cache_search`, `gameval_search`). Recordings hold other players' names and chat: cite ids and packets
only, never commit or quote them.

## The criteria (the dev, before any code)
- One criterion per mechanic the wiki page or the recordings show: what the player does, what happens (anims, spot anims, sounds,
  messages, dialogue order, varps per stage, interfaces, tick timings), its `source`. A guess or a reconstruction says so.
- What a client can see is `steps`, so that every later landing replays it.

## The check (the dev before `hd ready`; a judge once, each judged row)
1. Re-read each source; never trust the criteria's quotes.
2. What a scenario replays is compared with the source by its steps. Timings and effects a recording shows and no step reads: compare
   tick by tick, on a server of the checked tree (`tracks/fork/track.md`).
3. A divergence is fixed, never a caveat or a quirk entry; one the server cannot fix is `hd ask`, once.
   Only the user's answer to that accepts one.
4. Record per rule: matches, diverges (evidence), guess. A late find is also a missed criterion: add the row.
5. A remedy you prescribe agrees with the source you cite for it (a fix the cited recording contradicts is no remedy).
