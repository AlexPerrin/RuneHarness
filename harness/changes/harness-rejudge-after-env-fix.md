---
slug: harness-rejudge-after-env-fix
track: harness
priority: P2
---
# A judge verdict that failed only for an environment fact the dev then fixed (acc-9: the rsprot tag published with track.sh rsprot) parks the change: the head is unchanged, so the verdict is not stale, the dev's rerun has the same input and parks, and no judge is re-run (fork-revision-243 waits on run 611 since 04:55 with nothing to rejudge). A dev submission after a FAIL, or a recorded environment fix, must make the verdict stale so judge_due re-runs.


