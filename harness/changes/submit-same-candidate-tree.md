---
slug: submit-same-candidate-tree
track: harness
priority: P2
---
# hd submit of a head whose staging candidate tree equals the previous head's records a new submission but gates the old candidate



## alert 81 fault 395 (×1, first 2026-11-09T18:10:52+00:00)
hd submit of a new head whose staging candidate tree equals the previous head's (fork-presence-push-not-delivered: 810fef35c and bb9b886 both tree b22f933, they differ only in import order the staging merge normalises) records a new submission but no gate: gate jobs and check_result are keyed by the staging tree, so the failed gate of 810fef35c (ci run 42670001013 on gate sha 59ebf27, T 810fef35c) stood for bb9b886 and run 395 was briefed with it; ci and spotless test the PR tree (head on upstream main), which the key does not carry. Same mechanism as fork-spotless-wrong-tree.
