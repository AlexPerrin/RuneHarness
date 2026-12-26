---
slug: h-client-state-doc-conflicts
track: harness
priority: P2
---
# Every client change writes its probe figures into docs/client-state.md, so parallel changes conflict at ship

After client-mobile-worldmap-close-walks resubmitted over a merged main, its ship failed again twice on 'conflict: docs/client-state.md' (state/client-mobile-worldmap-close-walks/ship-031b0f72f30b.log; ship-c37f6d794ec3.log also had docs/progress.*, since handled by h-progress-stamp-conflicts). The client track's state-doc check makes each change carry its probe's figure and report name in that shared file, so whichever ships second goes back to a dev and a judge. Done when two client changes from one main, each satisfying the client seed criteria, merge cleanly on docs/client-state.md by the candidate's merge (git merge-tree), with a test.
