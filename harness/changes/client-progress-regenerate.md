---
slug: client-progress-regenerate
track: client
priority: P2
deps:
- h-progress-stamp-conflicts
---
# docs/progress.md on main is the stamped form: regenerate it once, alone

h-progress-stamp-conflicts's progress.py writes docs/progress.md with no date or commit and a constant line between metric rows, and drops docs/progress-history.csv (git log -p docs/progress.md is the history). It rewrites the file only when a metric moved, so two changes that both move metrics over main's present stamped file still conflict (measured: evidence/h-progress-stamp-conflicts/real-merges.txt). In the clone: rm docs/progress.md, then track.sh progress <slug>, commit. Done when main's docs/progress.md is the new form with no metric changed by it, progress-history.csv is gone, and nothing else in the diff.
