---
slug: fork-integration-area-key-registered
track: fork
priority: P3
---
# Integration tests fail to start on the staging build: AreaIndex 'Key already registered'

Found by dev run 402 (fork-private-filter-reverts-at-login) and seen before in fork-presence-push-not-delivered's test.log: tracks/fork/track.sh test on the staging build copy fails :api:net:integration (IdleLogoutTest, LogoutCycleTest) and :content:generic:generic-locs:integration (BankEquipmentTest, EquipmentStatsEquipTest, FenceCrossingScriptTest, WaterSourceScriptTest) with initializationError: IllegalArgumentException 'Key already registered: 823053567' at org.rsmod.game.area.AreaIndex$PackedAreaMap.register (AreaIndex.kt:203) from dev.openrune.map.GameMapDecoder.putAreas. Unit tests pass. Unknown whether upstream main alone shows it. Done when every integration test of those modules starts and passes on the staging build.
