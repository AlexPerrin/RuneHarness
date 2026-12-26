---
slug: client-protmap-unbound-not-fallback
track: client
priority: P3
---
# protmap check-module reports a prot the Android module does not bind as 'falls back to desktop', but RSProt has no such fallback

tools/protmap/rsprot.py names an unbound prot 'falls back to desktop <Codec>'. In RSProt osrs-243 an unbound server message throws in MessageEncoderRepository.getEncoder and is lost, and an unbound client prot is bound to AndroidUnknownPacketDecoder. check-module therefore passed the module with PACKET_GROUP_START, WORLDENTITY_INFO_V7, REBUILD_WORLDENTITY_V2, HISCORE_REPLY and SET_WEBSITE_TOKEN unbound (evidence/client-port-243/check-module-243.3-7dafe0ab.txt), and the lost packet group crashes the app after a reconnect (fork-android-rsprot-243-packet-group). Done when check-module reports each unbound prot as not bound, and fails on an unbound server prot the client reads, with a test.
