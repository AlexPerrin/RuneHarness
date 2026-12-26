---
slug: filestore-staging-merges-main-309
track: filestore
priority: P2
---
# FileStore staging merges upstream main 3.0.9 (4c314fb), which OpenRune main at revision 243 pins

Run 580 (fork-revision-243): upstream OpenRune-Server main 8e0825edb (revision 243) pins or2 = 3.0.9; the fork's staging FileStore (fork/staging 199a588, upstream 1ba745b '242' plus filestore-cs2-group-name-hash) publishes 3.0.8, so tracks/fork/track.sh build fork-revision-243 stops at 'Could not find dev.or2:definition:3.0.9' (state/fork-revision-243/build-a077bc11...-1.log). Upstream FileStore main 4c314fb '3.0.9' (ReadOnlyCache, cs2 dump fixups for 243) merges onto fork/staging without conflict (git merge-tree). Done when a FileStore head at upstream main 4c314fb plus staging's own commits publishes 3.0.9 and fork-revision-243's build resolves it.
