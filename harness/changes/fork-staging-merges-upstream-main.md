---
slug: fork-staging-merges-upstream-main
track: fork
priority: P2
upstream: false
deps:
- h-dupe-gate-staging-heads
---
# Upstream main does not merge onto staging (GoblinDiplomacy.kt conflict)

Run 365 (2026-11-09): tracks/fork/track.sh build fork-players-see-each-other, with dev/fork-players-see-each-other at upstream main eb13aa2eb (no commit of its own), stops at 'conflict: content/quest/src/main/kotlin/org/rsmod/content/quest/area/goblinvillage/GoblinDiplomacy.kt'. Upstream merged Goblin Diplomacy as #367 (eb13aa2eb); staging (7fba4ff1f, merge-base with upstream main 3b11cf30c) carries the fork's own Goblin Diplomacy heads (4e99d2105..0cbfe5236 and earlier), which conflict with it. So no change branched off current upstream main can build a candidate on staging. Done when a head at current upstream main merges onto staging and track.sh build succeeds for it.
