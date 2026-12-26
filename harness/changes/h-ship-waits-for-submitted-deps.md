---
slug: h-ship-waits-for-submitted-deps
track: harness
priority: P1
---
# a ship carries same-track deps that are unjudged or FAILed to the live branch

2026-12-25T18:18:52Z: ship 78fdd8ac4fae (client-probe-no-leave-game, PASS at run 690) moved osrs-plugins-reverse main to a head that merges its submitted dep client-port-243 (1665eb7, criteria not judged, dev run 687 live) and that dep's dep client-reverse-archive-243-rest (343b444, verdict FAIL 5 criteria, run 686, dev run 688 live). The ledger then marked all three landed and done (event 'done: done' 18:19:02), so client-official read 'nothing open' and a plan run (693) came due. decide.deps_live lets a same-track submitted dep join the candidate and says 'its landing is waited for before the card or the ship, upstream_dep_wait', but decide.ship_due (tracks without upstream) waits on no dep and there is no upstream_dep_wait in decide.py. Done when a change is not shipped while a dep in its candidate is neither landed nor closed, and a ship never marks a dep landed that has no passing verdict, each with a test.
