---
slug: h-filestore-test-cache
track: harness
priority: P2
---
# filestore track: test gives the FileStore tests the cache they read (../data/cache)

tracks/filestore/track.sh test runs gradle test in the build copy, but 19 tools tests (CacheFileIndexTest, CodecByteRoundTripTest, ItemSpriteDumpTest, NpcSpriteDumpTest, ObjectSpriteDumpTest) load Cache.load(File("../data/cache")) and upstream git-ignores /data, so the build copy has none: FileNotFoundException at e.g. CacheFileIndexTest.kt:19, 'BUILD FAILED' for every FileStore head, main included (gate log state/filestore-cs2-group-name-hash/gate-463dc76491c6.log). The test verb must put a cache at <copy>/data/cache (the cache upstream's tests expect: an OSRS cache of the revision the head targets, e.g. the one the fork's server builds from) before gradle test, mounted into the container. Proof: track.sh test filestore-cs2-group-name-hash passes at 45516d0; a test.
