---
slug: central-friend-del-no-offline-push
track: central
priority: P2
deps:
- central-rights-test-mod
- fork-presence-push-not-delivered
---
# A friend delete sends the deleter no presence update (the deleted friend stays off the list)

Central SocialService.handleFriendDel (central-app/src/main/kotlin/dev/or2/central/social/SocialService.kt:280, staging) calls pushFriendOfflineToOwner (:381-397), which pushes a FriendPresencePush owner=the deleter, friend=the deleted target, world 0 to the deleter's world after the graph removed the friend. The game server writes it as UpdateFriendList OfflineFriend, so the client, which already dropped the entry on its own FRIENDLIST_DEL, gets the deleted friend back as Offline; a re-add then answers 'h... is already on your friend list' from the client's own list. Repro (run 381, fork-friend-add-updates-list stack, desktops 7780/7781, accounts h31989f1471/h31989f1472): on 7780 Add Friend h31989f1472 -> list shows it World 255; Del Friend h31989f1472 -> list shows h31989f1472 Offline (interface 429:11). Official (evidence/fork-friend-add-updates-list/accuracy.md acc-5): the client drops the entry itself on delete and the server sends no update; the list stays without the entry and a later add succeeds. Done when a delete leaves the deleter's list without the entry (no presence push to the deleter for the deleted friend), checked in game on a desktop of the fork stack with the fork head fork-friend-add-updates-list; the visibility-change frames to other owners (:279) stay.
