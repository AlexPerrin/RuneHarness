---
slug: fork-staging-merges-main-d91e50c8d
track: fork
priority: P2
---
# Upstream main d91e50c8d (Vorkath, #640) merged onto staging fails buildCache: varp 65465 is held twice

Run 715 (fork-android-client-mobile-gameframe): tracks/fork/track.sh build with the dev branch at upstream main d91e50c8d merges onto staging 35deb9a43 but stops at :or-cache:buildCache: "Mapping conflict in table 'varp': value '65465' is already mapped to key 'varp.hunter_rumour_reshuffled'". Upstream's content/bosses/vorkath/src/main/resources/gamevals.toml takes vorkath_real_quest_stage = 65465; staging's content/skills/hunter/pack/src/main/resources/gamevals.toml has hunter_rumour_reshuffled = 65465 (the hunter head's). Staging carries upstream main to e69cbfb88. Every dev branch cut from upstream main at d91e50c8d or later fails to build until then. Done when hunter_rumour_reshuffled is renumbered (tracks/fork/server/gamevals.py assign) on the head that owns it, staging carries d91e50c8d, and a track.sh build of a head at current upstream main succeeds.

## The gamevals criterion fails on every candidate until then
gamevals.py check on fork/staging 35deb9a43 itself (and so on run 715's candidate, whose own head passes) fails on two ids upstream d91e50c8d took: enum.hunter_pouch_contents = 65467 (upstream enum.fremennik_name_prefixes) and varp.hunter_rumour_reshuffled = 65465 (upstream varp.vorkath_real_quest_stage). Both are renumbered; done also when gamevals.py check passes on fork/staging.

## Also blocks fork-android-rsprot-243-packet-group
Run 723: gamevals.py check on its head 6fad46a20 (staging 35deb9a43 plus one commit with no gameval line) fails on the same two ids alone, enum.hunter_pouch_contents and varp.hunter_rumour_reshuffled.

## Also blocks server-world-switcher
Run 737: the fork CI of its candidate 0cce3795bf27 (run 51827689349, 'Compile and run tests') fails only :api:bosses:test, the 4 ProjectileAccuracyGraphicTest cases that upstream d91e50c8d itself fixes (the isActive answer in the test's mock). The gate passes there only once staging carries d91e50c8d; its head needs no change for it.
