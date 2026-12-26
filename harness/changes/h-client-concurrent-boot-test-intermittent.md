---
slug: h-client-concurrent-boot-test-intermittent
track: harness
priority: P2
---
# The client track's concurrent-boot test fails intermittently: both ups get the same relay address

tracks/client/test_track.py test_concurrent_boots_take_distinct_ports failed in 1 of 2 full-suite runs (0 of 12 alone, 6 of those on 0f6763c's scripts): both ups got relay 127.0.0.2 while their ports differed (5560, 5562). Seen by run 837; not diagnosed, possibly the first up's down freeing its relay before the second picks one. It can fail the client-tools criterion of any harness change. Done when the cause is shown (a real shared-relay race in up is fixed; a test-only race is fixed in the test) with a test that fails on it.

## alert 149 fault 837 (×1, first 2026-12-26T02:30:46+00:00)
tracks/client/test_track.py test_concurrent_boots_take_distinct_ports is intermittent: in 1 of 2 full-suite runs (0 of 12 alone, 6 of them on 0f6763c's scripts) both ups got relay 127.0.0.2 while their ports differed (5560, 5562); not diagnosed, possibly the first up's down freeing its relay before the second picks one. It can fail the client-tools criterion of any harness change
