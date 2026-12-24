---
slug: gate-ci-format-ratchet-origin
track: harness
priority: P2
---
# gate-ci Formatting fails on files no fork change touches: format.yml's spotless ratchets from origin/main and on the fork origin is AlexPerrin/OpenRune-Server, not upstream, so the ratchet base differs from the one the head is meant for



## alert 89 fault 431 (×1, first 2026-11-10T01:15:12+00:00)
gate-ci Formatting fails on files no fork change touches: format.yml's spotless uses ratchetFrom(origin/main) and on the fork origin = AlexPerrin/OpenRune-Server, whose main (31241beef, 2026-10-31) is 42 commits behind upstream main; so upstream main's own unformatted files (RSCM.kt, ToaEncounter.kt, PathingEntityCommon.kt, AlchemyScript.kt, ... run 42733365488) are ratcheted in. fork-friend-add-updates-list touches none of them (its api:net files pass). Root fix in the harness: gate-ci keeps the fork's main at upstream main (or pushes the gate with that ref) before the Formatting run; fork-spotless-wrong-tree does not cover this.
