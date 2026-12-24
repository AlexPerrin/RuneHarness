---
slug: h-staging-deploy-filestore-composite
track: harness
priority: P1
---
# the staging deploy with a FileStore composite fails: filestore/track.sh refuses slug staging, and the failed deploy is silent and never retried

tracks/fork/build/build.sh (staging|live allowed) publishes a FILESTORE composite through tracks/filestore/track.sh publish "$slug", which refuses slug staging (line 22: 'no change "staging"', state/staging/build-f20d845cb4fb..._f463dc76491c6-1.log line 1); gradle then fails in filestore.init.gradle on the missing .worktrees/staging-filestore/.m2. So fork/staging 57c4160b4 with FileStore staging 199a588 has not deployed since 2026-11-13 05:37: job deploy f20d845cb4fb_c4ec386281992_f463dc76491c6:fork-4-ef0016d3a6fb holds ok=0, the live record stays afdd657, and fork-242-cs2-group-3741-hash0, filestore-cs2-group-name-hash, the two hunter changes and what depends on them wait on 'not yet live'. Also: a failed deploy job raised no open alert, and the fixed script must lead to a new deploy of the same tree (the job key's recipe digest has to cover the scripts the deploy runs, or equivalent). Done when the staging deploy of this composite succeeds through the pass.
