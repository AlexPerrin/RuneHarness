---
name: accuracy
description: "A server feature against the official game: its criteria written from RSProx recordings, the cache and the wiki before any code, and behaviour checked against them (the dev before `hd ready`; a judge for a judged row)."
---
# Accuracy (judgment; the facts come from scripts and tools)

## Sources, in order
Asked for each claim by itself, as upstream's reviews do; a later source answers only what the earlier ones leave open.
1. RSProx recordings of the same action on a normal world, of a revision and conditions that fit.
   A value that only a Leagues (or other special world's) recording shows proves nothing of a normal world: it is said to be so, in the criterion's
   `source` and in the PR. Look for a normal-world one before it is used.
2. The cache of the target revision: definitions, ids, params, stored values. A definition alone does not prove what happens in play.
3. The OSRS wiki, with Mod posts: its revision and update history checked, and what rests on it alone said to. It never overrules a recording or the cache.
   Where sources disagree, check the revision, the variant and the action again, and cite both.
4. LostCity and other reference implementations: evidence for a guess, never a source; "per LostCity <file>" in the spec.
5. The RuneLite plugins that read the mechanic.
Facts: `grep -liE <packet|text>` over the recordings and `grep -lF` over the clientscripts, in the folders `tracks/fork/track.md` names (Work); `osrs-mcp` (`wiki_page`,
`wiki_search`, `cache_search`, `gameval_search`). Recordings hold other players' names and chat: cite ids and packets
only, never commit or quote them.
A recording a review cites at rsprox.com is of another database than our folder's (rsprox.net), and is read there, at most 200 ticks a call:
`curl -s 'https://rsprox.com/recordings/<id>/?format=json&from=<tick>&to=<tick>'`. `context.lines` are its packets, `recording` has
its `world_type` and revision, `citation` is how to cite it. It is searched too, for the normal-world recording ours lack:
`curl -s 'https://rsprox.com/database?format=json&type=seq&query=<name or id>'`; https://rsprox.com/llms.txt has the other types and the limits.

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
