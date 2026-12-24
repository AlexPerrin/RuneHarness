---
slug: fork-mesanim-scared-missing
track: fork
priority: P2
deps:
- fork-hunter-dbrow-renumber-charter-guam
---
# mesanim.scared (13) is absent from the server cache: every chatNpc(scared, ...) throws 'Error Loading MesAnim'

Run 557 (judge fork-varp6240-npc-op-varbits at ffa3024, candidate tree 8ea2122342b1): Talk-to on the Doomsayer opens no dialogue; the server log shows IllegalStateException: Error Loading MesAnim at LumbridgeAdvisors.doomsayer(LumbridgeAdvisors.kt:42), chatNpc(mesanim("mesanim.scared"), "Dooooom!"). .data/gamevals/mesanim.rscm names scared=13 but ServerCacheManager.getMesAnim(13) is null in the build's cache. The same getter is used by EdgevilleLocals and HisFaithfulServants. Find why mesanim 13 is not decoded (cache revision, MesAnimDecoder, gamevals) and fix it at the root so every scared line plays; check the Doomsayer's Talk-to opens its dialogue in game. Evidence: evidence/fork-varp6240-npc-op-varbits/judge-ffa3024.md.
