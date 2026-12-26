---
slug: h-run-dir-git-falls-through
track: harness
priority: P1
---
# A git command meant for a scratch repo in a run's directory can act on the live checkout

A run's directory (state/runs/<id>, HD_DIR) lies inside the harness checkout, so git run there before or without its scratch clone finds the live repo. At 21:41 ET run 845's fixture (state/runs/845/exp.sh, later guarded by GIT_CEILING_DIRECTORIES) committed on the live main (e95145b2, user t, with the uncommitted harness/changes edits in it), checked out branches b and docsonly there and was reset back at 21:42:07; run 843's up failed meanwhile on missing files. Same hazard as alert 147. Nothing was lost this time (the edits are back in the working tree). Done when a run's git commands cannot reach the live checkout from its run directory by discovery (the run's environment or the directory's place makes it impossible, not a rule each script follows), with a test.

## alert 150 fault 843 (×1, first 2026-12-26T02:42:32+00:00)
21:41:13-15 ET: git commands of a test fixture (user t <t@t>, commit 'a' e95145b2, branches b and docsonly) ran in the live checkout /home/alex/RuneHarness and moved it off main, so the up of run 843 failed: mobile_login.py and hd.py were missing. Restored at 21:42:07 by another session (reflog); branches b and docsonly were left at ec65980c. Source not found; a 'python3 -m unittest tracks/client/test_track.py' was running at the time
