---
slug: h-candidate-central-follows-staging
track: harness
priority: P2
---
# A candidate's Central composite follows Central staging when its own head needs no unpublished Central head



## alert 98 fault 470 (×1, first 2026-11-13T01:34:05+00:00)
fork-staging-merges-main-242's candidate keeps the Central composite frozen at its submission (submission 202 composite_json central 97698f7, tree ba232ad43cf4), so after central-242-login-rsa-block-fits landed on Central staging (bc72caf, staging 9352e48 tree 4ec386281992) the qa judge's up still runs or:fb58e1624aa3_cba232ad43cf4 with the old Central; its 32-char session id overflows the 242 RSA block and RSProx rejects the login with 'Invalid RSA' (state/fork-staging-merges-main-242/desktop2.log:302, up-470.log 'the server refused the token'). track.sh up's file_central() only checks the Central reads file:// and serves sign-in, not that it is staging's. A judge rerun after a library dep lands never sees the fix: the candidate's composite should follow the library's staging (store.staging_composite) when its own head needs no unpublished library head.
