---
slug: h-fork-test-no-game-key
track: harness
priority: P3
---
# fork track.sh test: integration suites start without .data/game.key

Run 448 (fork-staging-merges-main-242, and earlier test.logs of fork-friend-add-updates-list, fork-private-filter-reverts-at-login, fork-presence-push-not-delivered, server-world-switcher): tracks/fork/track.sh test fails 13 integration suites (IdleLogoutTest, PvPFormulaTest, CoinTradesTest, LevelUpDeathTest, HomeTeleportTest, ThievingFailedLootTest ...) at initializationError java.nio.file.NoSuchFileException: .data/game.key from NetworkFactory.getRsaKeyPair. gate.sh gradle_check runs git clean -fdq on the build copy, which removes the git-ignored .data/game.key, and runs no generateRsa (build.gradle.kts registers it to create the key when missing). Done when track.sh test's integration suites find a game.key (e.g. the test task list runs generateRsa first) and none fails on its absence.
