---
slug: h-client-progress-criterion
track: harness
priority: P2
---
# Client track: progress.py runs on a client checkout and a seed criterion keeps docs/progress.md current at every landing

tracks/client/progress.py cannot run from the harness: ROOT is dirname(dirname(script)) = tracks/ (it was moved out of the client repo's tools/ unchanged), ApiCoverage is looked up at ROOT/tools/progress/ApiCoverage.java (now tracks/client/progress/ApiCoverage.java), and the protocol is read from ~/src/openrune-work/server-tools sidecar/rsprot.patch (v8, last commit 2026-10-25, osrs-241-android). So docs/progress.md, progress-history.csv, progress.svg and the README block of osrs-plugins-reverse have not moved since 2026-10-18/24 (client-progress-refresh).

The change:
1. progress.py takes the client checkout as its ROOT (argument or BUILD/CLONE env; inputs re/host/classes, re/runelite, docs/android-protocol.md, docs/plugin-host.md as files of that checkout, no git show HEAD) and an output checkout (default ROOT); ApiCoverage.java from its own directory; the protocol from the osrs-242-android sources jar the fork staging pins (gradle/libs.versions.toml rsprot version in ~/src/OpenRune-Server/.m2-rsprot/net/rsprot/osrs-242-android/<v>/*-sources.jar: the code the live server runs), not server-tools; --working and use_committed_protocol dropped. Its texts name no client tools/progress.py.
2. A verb tracks/client/track.sh progress <slug>: runs progress.py on the slug's build copy (after build) writing docs/progress.md, progress.svg, progress-history.csv and the README progress block into the dev clone, for the dev to commit.
3. A scripted seed criterion in tracks/client/track.md, progress | docs/progress.md carries the numbers progress.py computes at the head | script: bash $HD_ROOT/tracks/client/track.sh check-progress (gate.sh: progress.py --check in the build copy compares the metric table rows, | **name** | done | total |, not the date or commit line), so every client change, and so every landing, carries current progress.
Tests in tracks/client/test_track.py for the check (a stale row fails naming it, current rows pass). Then client-progress-refresh runs track.sh progress, commits the regenerated files and passes the criterion.
