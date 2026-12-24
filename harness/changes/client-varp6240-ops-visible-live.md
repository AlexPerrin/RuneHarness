---
slug: client-varp6240-ops-visible-live
track: client
priority: P2
deps:
- fork-varp6240-npc-op-varbits
---
# Hans' Age and the Doomsayer's Toggle-warnings show on the mobile once fork-varp6240-npc-op-varbits is live

On the live test server with the official Android client: after asking Hans how long you've been here, his menu shows Talk-to and Age; after the Doomsayer's first-time dialogue, his menu shows Talk-to and Toggle-warnings (cache rev 242 conditional ops on varbits hans_age_checked 16792 and doomsayer_intro 16791). Before either, only Talk-to. Spec: evidence/fork-varp6240-npc-op-varbits/accuracy.md.
