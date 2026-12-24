---
slug: fork-presence-push-not-delivered
track: fork
priority: P2
---
# Friend presence pushes from Central reach no player on the fork-friend-add-updates-list stack

On an up of fork candidate e104236 (fork-friend-add-updates-list, T ff090610e35c9df671524db54a84b177a189e58c_cba232ad43cf4, embedded Central = central-friend-del-no-offline-push 6c9494b merged with Central staging), no OP_SERVER_FRIEND_PRESENCE push reaches a player. Repro (desktops 7780 A h7ff2d2b881 / 7781 B h7ff2d2b882, each has the other on its list): A sets Private 'Show none', and B's 429:11 still shows A 'World 255'. B sets 'Show none', and A's list still shows B 'World 255'. A deletes B under 'Show friends', and B still sees A 'World 255'. Both are online at Central, because their social actions get Central replies. On an up of fork staging 4fd1b946 with the same Central, the same steps deliver the pushes (B sees A Offline). Central's SocialService emits the frames (a unit check gives FriendPresencePush owner=B world 0 on the delete), so the loss happens between Central's WorldConnectionRegistry.push and OpenRuneCentralWorldLink's inbound push watch (subscription and attach after Central's start, or the watch's reconnect), or the e104236 stack drops them. Done when, on a fork-friend-add-updates-list up, a private-filter change and a friend delete under 'Show friends' update the other player's list in game. Evidence: evidence/central-friend-del-no-offline-push/ingame.md (dev run 387).
