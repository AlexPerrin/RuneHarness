---
slug: h-submit-same-head-keeps-frozen-composite
track: harness
priority: P2
---
# hd submit of an unchanged head keeps the old Central composite: Ledger.following needs a deps marker, so the candidate never follows Central staging



## alert 100 fault 474 (×1, first 2026-11-13T01:57:59+00:00)
hd submit of the same head a23b5b0 (after fd6c62c) keeps submission 202's composite central 97698f7 with no deps marker, so Ledger.following leaves it as built; Central staging is 9352e48 (holds bc72caf). The candidate fb58e1624aa3 still runs the pre-RSA-fix Central, so acc-1/acc-2/playable/accuracy cannot pass on a rejudge until the stored composite follows staging.
