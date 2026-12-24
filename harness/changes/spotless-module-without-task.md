---
slug: spotless-module-without-task
track: harness
priority: P2
---
# fork track.sh spotless runs :build-logic:spotlessCheck for a head that touches build-logic, which has no spotlessCheck task; it should skip projects without the task (fork-hunter-dbrow-renumber-upstream's spotless row fails twice on it)


