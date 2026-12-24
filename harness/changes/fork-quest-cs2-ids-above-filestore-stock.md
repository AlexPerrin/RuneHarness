---
slug: fork-quest-cs2-ids-above-filestore-stock
track: fork
priority: P2
---
# Quest clientscripts 10336/10337 fall inside the stock range once the FileStore head raises the stock maximum to 10348

Every candidate built with the FileStore head (filestore-cs2-group-name-hash) fails :or-cache:buildCache: 'Custom clientscript ids inside the stock range (stock maximum 10348) shadow stock scripts; renumber them from 10349: [10336 quest_available_set, 10337 quest_policy_complete_set]' (state/fork-hunter-synth-telegrab-cast-id/build-ce8d58b037b965f052b74b1e03be619d30f6189c_c4ec386281992_f463dc76491c6-2.log:461). The ids are the fork's, not upstream's: upstream main has quest_available_set = 45550; fork staging commit 4f21a88bf (from fork-staging-merges-main-242, 'Quest clientscripts follow the revision 242 stock maximum (10335)') renumbered them to 10336/10337 in content/quest gamevals.toml, .data/gamevals/clientscript.rscm, quest pack cs2/symbols/clientscript.sym and QuestPolicySyncScriptTest. The FileStore head now counts stock scripts up to 10348. Fix: renumber on staging from the stock maximum the build computes (10349+), ideally so the numbering follows the computed maximum rather than a hard-coded value that breaks on the next stock rise. Blocks every build with the FileStore head. Done when a candidate with the FileStore head passes :or-cache:buildCache.
