---
slug: h-waive-keeps-failed-gate
track: harness
priority: P2
---
# Waiving a failed scripted criterion leaves its failed gate standing

hd answer's waive effect marks the criterion waived, but the gate job that failed on it keeps its result, so decide.dev_due still reads 'gate failed twice' and lists a dev that can change nothing (fork-friend-add-updates-list: ask 60 waived ci at 21:54Z, run 770 listed at 22:27Z on the ci failure; cleared by hand with hd regate). Done when a waiver of a criterion a gate failed on runs that gate again (or reads it as passed without it), with a test.
