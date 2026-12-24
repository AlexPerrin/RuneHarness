---
slug: h-dep-composite-merges-staging
track: harness
priority: P1
---
# A staged candidate with a library dep builds that dep merged onto the library's staging, not the dep's head alone

hd.py dep_inputs(staged=True) puts a Central/FileStore dep's head in place of that library's staging composite (the 'shortcut:' comment at hd.py:199). A dep head off upstream main lacks what the staged server needs from the library's staging, so the candidate does not compile. Repro (run 385, 2026-11-09): tracks/fork/track.sh build fork-friend-add-updates-list (dep central-friend-del-no-offline-push, head 6c9494b on Central origin/main d694191) built CENTRAL=…:6c9494b; the staged fork tree calls GameToCentralPackets.tokenLogin (api/net/.../central/WorldLinkPacketDsl.kt:45, from staging's token login), which only Central's staging has: 'Unresolved reference tokenLogin', build log state/fork-friend-add-updates-list/build-ecb89c139683811017366ec834e17f91ab7fb3bd_c7ab37c99d9da-1.log. 6c9494b is already on fork/staging of Central. Fix at the mechanism: a staged candidate's library composite is that library's staging composite with every unlanded dep head merged in (or nothing to add when the dep head is already an ancestor of the library's staging), the same composite the deploy would run. Done when tracks/fork/track.sh build fork-friend-add-updates-list compiles with the Central dep present.
