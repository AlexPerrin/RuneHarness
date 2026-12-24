---
slug: h-reply-only-card
track: harness
priority: P2
---
# A maintainer reply gets its own card when its package has nothing else to publish

A triaged ask's answer (hd answer <slug> r) writes evidence/<slug>/pr-reply-<comment id>.md, and publish.py posts it only as the comment step of the feature's package card, after its push and green CI. When the package cannot publish (pr-feat-hunter-fork: blocked since 2026-12-12, member fork-hunter-cape-teleport-upstream-480 depends on fork-staging-merges-main-242, which names no feature; card 14 held), the answer to Mark7625's 'Is this something you plan on finishing?' on OpenRune/OpenRune-Server#408 (comment 7887464219, answered 2026-12-24) has no card at all, so a maintainer's question waits on unrelated code. Done when an answered reply whose package has no card due is shown as a card of its own (the PR, the exact comment text, one act: comment) in the driver's chat, published by hd publish only after the user's approve, recorded so the package's later card does not post it again (publish.py's answered set); a reply that rides a package card due anyway stays in that card; tests over a ledger snapshot of both cases.
