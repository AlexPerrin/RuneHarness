---
slug: fork-boss-projectile-tests-isactive
track: fork
priority: P2
---
# ProjectileAccuracyGraphicTest fails: EncounterRegistry.isActive has no mock answer (#603 beside #638)

Seen in the fork CI of server-world-switcher (run 51827689349, d6586640a, 'Compile and run tests'): :api:bosses:test, 86 tests, 4 failed, all in api/bosses ProjectileAccuracyGraphicTest: 'a flight past the anim delay limit sends the block anim ticks later', 'an accurate zero shows the impact graphic and sound', 'a failed accuracy roll shows only the miss graphic', 'the launch sound follows the projectile and precedes the impact sound'. Each throws MockKException: no answer found for EncounterRegistry.isActive(BossEncounter). server-world-switcher does not touch api/bosses.
Suspected, not proven: upstream main itself is broken. The test came with 71a94e2a7 (Chaos Fanatic, #603) and the isActive check with d4f93fb77 (#638), merged minutes apart.
First run :api:bosses:test on upstream main alone (e69cbfb88 or later) to confirm it and that upstream has not fixed it since; if it is not upstream's, name the real cause. Done when the cause is shown on upstream main and :api:bosses:test passes there with the fix, the isActive check of #638 kept in the production code.
