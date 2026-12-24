---
slug: h-regate-recomputes-candidate
track: harness
priority: P2
---
# hd regate re-gates the recorded candidate tree, never recomputed on the current staging



## alert 114 fault 575 (×1, first 2026-12-16T04:11:27+00:00)
hd regate re-gates the submission's recorded candidate tree, never recomputed: fork-mesanim-scared-missing's candidate 610486080025 was made on staging before the renumber 7d1cd6a landed (8e4a333), so regate failed gamevals again on the stale base; a resubmit of the same head f6a3ac5 made candidate 4ccfe04 on current staging, where gamevals check passes. regate (or the pass) should rebuild the candidate when its base moved.
