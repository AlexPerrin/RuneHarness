---
slug: fork-staging-merges-main-599c8b7
track: fork
priority: P2
---
# Upstream main 599c8b77b does not merge onto staging (Sessions.kt, SkillcapeTeleportTable.kt, SkillcapeTeleportScript.kt)

Run 547 (fork-varp6240-npc-op-varbits): the brief's clone branched at upstream main 599c8b77b ('Fix Delrith summoning cutscene lock (#550)'), 124 commits past fork/main 31241beef, which is all staging (57c4160b4) carries of upstream. tracks/fork/track.sh build fork-varp6240-npc-op-varbits stops at 'conflict: api/net/src/main/kotlin/org/rsmod/api/net/rsprot/player/Sessions.kt content/travel/skillcape-teleports/pack/src/main/kotlin/org/rsmod/content/travel/skillcapes/pack/SkillcapeTeleportTable.kt content/travel/skillcape-teleports/src/main/kotlin/org/rsmod/content/travel/skillcapes/SkillcapeTeleportScript.kt'; git merge-tree fork/staging 599c8b77b shows the same three files with the change's own commit (ffa30243b, Lumbridge Hans.kt and LumbridgeAdvisors.kt only) out of it. So no change branched off current upstream main builds a candidate. Done when a head at upstream main 599c8b77b merges onto staging and track.sh build succeeds for it.
