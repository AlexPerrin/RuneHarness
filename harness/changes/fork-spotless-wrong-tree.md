---
slug: fork-spotless-wrong-tree
track: harness
priority: P2
---
# fork spotless criterion checks the head merged with staging while gate-ci checks it merged with upstream main, so spotless passes what CI rejects



## alert 80 fault 394 (×1, first 2026-11-09T18:07:14+00:00)
fork spotless criterion checks the candidate build copy (head merged with staging, whose import order differs) and reports UP-TO-DATE, while gate-ci's 'Check formatting' runs on the gate merge with upstream main; 810fef35c passed spotless locally but failed :api:net:spotlessKotlinCheck remotely (import order in OpenRuneCentralWorldLink.kt)
