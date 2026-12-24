---
slug: h-dupe-gate-staging-heads
track: harness
priority: P2
---
# dupe-tests gate counts staging's own content in a head that merges staging

Run 369 (2026-11-09): fork-staging-merges-upstream-main's head d200a83e2 is upstream main eb13aa2eb merged into staging 7fba4ff1f (the only shape a staging repair can take: the head must merge onto staging). tracks/fork/server/text.py dupes diffs BASE...HEAD (merge-base eb13aa2eb), so every line staging carries over upstream main counts as the change's own: the gate fails on content/other/commands (staging's TestCommands.kt, 219 lines, fork-only) although the merge itself adds no line (git show --cc HEAD is empty). Root cause: the scripted criteria take 'the change's lines' as BASE...HEAD, which is true only of a head off upstream main. Fix in the shared code: a line is the change's when neither upstream main nor staging has it (an added line of both BASE...HEAD and staging...HEAD), for dupes and any other criterion reading the head's own diff. Done when the gate of d200a83e2 passes dupe-tests and a head off upstream main that adds an inv* call without a test still fails it.
