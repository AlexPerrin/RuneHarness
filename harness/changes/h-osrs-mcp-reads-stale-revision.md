---
slug: h-osrs-mcp-reads-stale-revision
track: harness
priority: P2
---
# osrs-mcp answers gameval and cache lookups from revision 242 while staging is 243

mcp/osrs-mcp.sh mounts .data/gamevals-binary and .data/cache of the tools tree (~/src/openrune-work/server-tools/src, gamevals.dat of 2026-10-16), not the staging tree's, which fork-revision-243 moved to 243. gameval_search and cache_search then answer 'no match' for official 243 names (varbit.lumbridge_guide_met 16839, obj ids above 34645), so a dev or qa concludes no official id exists (fault 855). Done when the lookups answer from the revision of the staging head, following later revision moves without a manual step, with a test.

## alert 152 fault 855 (×1, first 2026-12-26T03:25:16+00:00)
osrs-mcp gameval_search/cache_search read revision 242 (~/src/OpenRune-Server/.data/gamevals-binary), while the tree is 243: varbit.lumbridge_guide_met (16839, official) and obj ids above 34645 answer 'no match', so a dev and qa conclude there is no official id
