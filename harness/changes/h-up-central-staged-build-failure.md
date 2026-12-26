---
slug: h-up-central-staged-build-failure
track: harness
priority: P2
---
# An up goes on with an old tree when Central's staged build fails, and a judge is dispatched on a candidate that cannot be played

Seen by run 787 (server-clan-channels). 1) tracks/fork/track.sh central_staged: when its build.sh call fails (merge conflict), it goes on to print build.json's old T, so up runs that tree and ends at javcheck with 'non-local hosts' instead of naming the conflict. 2) The pass dispatched qa judge on the candidate 6e8755628 of 2026-11-07, whose tree has no token login (no desktop can log in) and whose head 1eb2650 conflicts with staging and upstream main: the head's dev had that to fix before any judge. Done when a failed build ends up with the build's own error, and a judge is only dispatched on a candidate made of the current staging (else it is remade, or the conflict lists the dev), each with a test.

## alert 140 fault 787 (×1, first 2026-12-25T23:43:44+00:00)
track.sh up (fork): central_staged's build failing on a merge conflict is not seen (T=$(central_staged) goes on with build.json's old T), so up ends later at javcheck with 'non-local hosts' instead of naming the conflict; and hd dispatched a judge on a candidate of 2026-11-07 whose head conflicts with staging and whose tree has no token login, so no desktop can log in
