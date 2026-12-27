---
track: fork
priority: P2
---
# Hans' Age and the Doomsayer's Toggle-warnings ops never show: the server never sets varbits 16792 and 16791 (varp 6240 bits 24, 23)

Run 538 (client-android-242-play): the live cache (osrs-openrune /app/.data/cache/LIVE, archive 2 group 9) gives Doomsayer 6773 and Hans 3105 a conditional op override (NpcType opcode 252) blanking op index 2 (Toggle-warnings, Age) while varbit 16791 / 16792 (varp 6240 bits 23 / 24) is 0; the official Android 242 client resolves it and shows only Talk-to for both (its real menu, evidence/client-android-242-play/play-242.txt); nothing at 57c4160b46 sets those varbits. Find the official value and when it is set (RSProx recordings and the wiki first), set it as official does, and check live that both ops show on the mobile.

## Answered under v9
- The Doomsayer's Talk-to throws Error Loading MesAnim at its first line (mesanim.scared, id 13, missing from the server cache; pre-existing, shared by Edgeville and His Faithful Servants), so doomsayer_intro, Toggle-warnings and the new dialogue (acc-3, acc-4, acc-5, playable) cannot be reached in game. Filed fork-mesanim-scared-missing. Hans' half passes.
  → w
- Run 565 (dev) has nothing to change: head ffa3024 passes Hans' half and every failing row (playable, accuracy, acc-3/4/5) is the Doomsayer dialogue throwing at mesanim.scared, the dep fork-mesanim-scared-missing (submitted f6a3ac5, gate running, not landed). Resubmitting the same head is not allowed. Recommend waiting for the dep to land, then re-judging ffa3024.
  → w
- Judge run 578 recorded no verdict: candidate 8ea2122342b1 (built 2026-12-12) lacks the landed dep fork-mesanim-scared-missing (f6a3ac5, on staging 079ea0f76; the candidate's mesanim.toml has no mesanim.scared), so judging it repeats run 557's FAIL on playable, accuracy, acc-3/4/5. Remake the candidate on the current staging and deps (hd regate fork-varp6240-npc-op-varbits), build and gate it, then re-judge ffa3024. Harness defect filed (hd fault 578).
  → w
- The build of candidate a7aa73749bd1 fails outside this change: it stacks the unlanded FileStore head bc153c50dae9 (or2 3.0.9) under server staging pinning or2 3.0.8, and filestore.init.gradle resolves dev.or2 only from that head's Maven dir (alert 118, same mechanism as filestore-up-staging-dev-or2). Nothing in this branch (Hans.kt, LumbridgeAdvisors.kt) can fix it; resubmitting ffa3024 unchanged would fail the same way.
  → harness
