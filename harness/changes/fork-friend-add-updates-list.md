---
slug: fork-friend-add-updates-list
track: fork
priority: P2
deps:
- central-friend-del-no-offline-push
- fork-hunter-dbrow-renumber-upstream
- h-dep-composite-merges-staging
---
# A friend added appears on the adder's friends list at once (UPDATE_FRIENDLIST on add)

FriendListAddHandler (api/net/.../rsprot/handlers/FriendListAddHandler.kt) does nothing on CentralSocialResult.Ok, so the client's list never gets the new friend until the next login's writeCentralSocialSnapshot (LoginScript.sendSocial). The ignore handlers already refresh the snapshot. Official: the added friend shows on the list at once, online with its world or offline. Repro (run 376, 2026-11-09 ~11:15 ET, live stack): mobile of client-api-probe-self-setup (h2b9e57c3em) logged in, the desktop h2b9e57c3e1 logged in on the live stack; on the mobile, Friends tab 429 -> Add Friend (429:14) -> 'h2b9e57c3e1': no chat message, list_friends stays {count:0}, interface 429 shows the empty-list text; a second add answers 'That player is already on your friend list.' (Central stored it). The api probe's Nameable (2) and ChatPlayer (1) rows read unreached for this (evidence/client-api-probe-self-setup/api-probe.tsv). Done when an add puts the friend on the client's list at once (UpdateFriendList with that entry, online/world or offline as the presence push writes it), and a delete removes it, checked on a mobile or desktop with list_friends.
