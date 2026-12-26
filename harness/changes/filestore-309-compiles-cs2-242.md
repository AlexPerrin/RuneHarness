---
slug: filestore-309-compiles-cs2-242
track: filestore
priority: P2
---
# FileStore head bc153c50dae9 (or2 3.0.9) fails to compile the CS2 bundle 242.1 that server staging (revision 242) installs

Run 591 (fork-varp6240-npc-op-varbits): with filestore.init.gradle now resolving dev.or2 3.0.9 from the stacked FileStore head bc153c50dae9 (filestore-staging-merges-main-309), the candidate a7aa73749bd1 gets past dependency resolution but :or-cache:buildCache fails: it installs CS2 project 242.1 (cdn.openrune.dev/cs2-bundles/242.1.zip) and the 3.0.9 compiler rejects its string-interpolation tags, e.g. SYNTAX_ERROR: extraneous input '<' in [proc,he_her_title].cs2:3 return("<str_he=<$string0>>..."), [proc,script4132].cs2:8, [clientscript,bond_main_init].cs2:18 (state/fork-varp6240-npc-op-varbits/build-a7aa73749bd1cab58c4178aff9960d670a1cbe49_c4ec386281992_fbc153c50dae9-3.log, lines 501-762). Staging with FileStore 3.0.8 builds the same bundle. Every server head built onto staging while bc153c50dae9 is stacked fails the same way, whatever its own code. Done when a FileStore head stacked under server staging at revision 242 lets tracks/fork/track.sh build fork-varp6240-npc-op-varbits pass :or-cache:buildCache (and, for 243, fork-revision-243's).
