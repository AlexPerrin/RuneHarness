---
slug: h-measure-probe-wait-ends-on-logout
track: harness
priority: P2
---
# client measure's probe wait never ends when the desktop client logs out without writing api-probe.tsv

Observed 2026-12-25: tracks/client/track.sh measure client-api f9b3abcc (pid 2963796) sleeps in the line-259 loop 34+ min. state/client-api/desktop1.log ends '[osrs-test] logout' at 11:16; no api-probe.tsv written; the java.exe (run1) is still alive, so 'a client gone' never holds and the wait never ends. Root cause: the wait's end condition is the client answering state, not the probe having finished or the client having logged out. Fix: end the wait on logout (observed fact) and report probe missing as the measure's result. Stuck job left running for the harness dev to inspect; do not kill it before the fix reads its state.
