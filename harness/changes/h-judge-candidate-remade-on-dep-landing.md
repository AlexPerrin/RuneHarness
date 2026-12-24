---
slug: h-judge-candidate-remade-on-dep-landing
track: harness
priority: P2
---
# a judge run is spawned on the old submission's candidate, which lacks a dep landed since; the candidate must be remade on the current base and deps before the judge



## alert 115 fault 578 (×1, first 2026-12-17T00:49:49+00:00)
judge brief for fork-varp6240-npc-op-varbits re-judges ffa3024 at candidate 8ea2122342b1 (built 2026-12-12), which lacks its dep fork-mesanim-scared-missing (f6a3ac5, now on fork/staging 079ea0f76): the candidate tree's .data/raw-cache/server/mesanim.toml has no mesanim.scared, so the up reproduces run 557's FAIL (Doomsayer Talk-to throws Error Loading MesAnim). decide.outdated re-judges on a dep's landing but keeps the old submission's candidate; the candidate must be remade on the current base and deps (as hd regate's make_candidate does) before the judge. No verdict recorded.
