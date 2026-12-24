---
slug: client-android-242-projanim-heights
track: client
priority: P2
deps:
- fork-android-rsprot-242-map-projanim-roles
---
# The official Android 242 client draws a server projectile with the heights and cycles the desktop sees

Once fork-android-rsprot-242-map-projanim-roles is live (its republished osrs-242-android module on the live test server): the mobile (official Android 242.3, OPENRUNE=1 LOCAL_AUTH=1) and a live desktop on the same server watch one bronze arrow (projanim.arrow, id 10) fired at a Man, as in run 538 (evidence/client-android-242-play/devtools-projectile-samples.txt). Done when the mobile's projectile reads getStartHeight 163 (or its start z equal to the desktop's), getEndHeight 146, start cycle before end cycle, and remaining cycles within a sample of the desktop's for the same arrow; RSProx recording 1098 (map_projanim_v2 bronze_arrow_travel: startheight 163, endheight 146, starttime 41 < endtime) is the official reference. Evidence: both devtools samples in evidence/<this slug>/.
