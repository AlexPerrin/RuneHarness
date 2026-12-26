---
slug: h-progress-stamp-conflicts
track: harness
priority: P2
---
# Every client change rewrites the progress docs' date and commit stamp, so parallel changes conflict at ship

tracks/client/track.sh progress writes a date+commit stamp into docs/progress.md and docs/progress-history.csv of the client repo; parallel client changes then conflict on those lines at ship, though check-progress compares only the metric rows. Seen by run 807: client-actor-server-tile's ship failed twice and the dev kept main's copies. Done when two client changes that regenerate progress merge cleanly (no stamp that changes without the metrics, history rows that do not collide), with a test.

## alert 145 fault 807 (×1, first 2026-12-26T00:51:26+00:00)
docs/progress.md and docs/progress-history.csv carry a date+commit stamp that track.sh progress rewrites on every client change, so parallel client changes conflict on it at ship though check-progress compares only the metric rows; run 807 kept main's copies
