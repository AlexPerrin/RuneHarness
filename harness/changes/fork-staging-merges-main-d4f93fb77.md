---
slug: fork-staging-merges-main-d4f93fb77
track: fork
priority: P2
---
# Upstream main d4f93fb77 does not merge onto staging (ConnectionHandler.kt, AccountLoadResponseHook.kt)

Run 665 (fork-staging-fullscreen-worldmap-varp-65536): tracks/fork/track.sh build with the dev branch at upstream main e69cbfb88 stops at 'conflict: api/net/src/main/kotlin/org/rsmod/api/net/rsprot/ConnectionHandler.kt api/net/src/main/kotlin/org/rsmod/api/net/rsprot/player/AccountLoadResponseHook.kt'. Staging 98c867170 carries upstream main to 8e0825edb; of the five commits since, d4f93fb77 (#638) replaces the login refusals with responseHandler.writeRefusedLogin(logger, ...) and drops tokenLogin's body, where staging's token login and reconnect heads use responseHandler.refuse(...), a shared login(...) and a TokenVerifier. Run 665's head (e197945f5 merged into staging) brought in only #636. Done when a head at current upstream main merges onto staging, keeping token login and reconnect working, and track.sh build succeeds for it.
