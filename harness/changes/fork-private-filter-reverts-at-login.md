---
slug: fork-private-filter-reverts-at-login
track: fork
priority: P2
---
# A player's Private chat filter reverts to 'Friends' at login

Found by qa run 400 on an up of fork-presence-push-not-delivered (candidate b22f933a442c, Central staging c022e2f6d72a5), desktops 7780 A h07be244c71 / 7781 B h07be244c72, world 255. A sets Private 'Show all' (162:18 reads On, B's 429:11 shows A 'World 255'), logs out (182:12) and the desktop logs back in: A's 162:18 reads 'Friends', and B, not on A's list, sees A 'Offline'. Reproduced twice, also after a RESUME restart. Login writes ChatFilterSettingsPrivateChat(snapshot.privateChat) from Central's social sync (CentralSocialClientPackets.kt), so Central's stored filter or the value the world sends it is 1 where A chose 0. Official game (wiki Chat Interface): the Private filter is kept across sessions. Done when A's chosen Private filter (each of Show all, Show friends, Show none) is the one A's tab shows and others' lists honour after a logout and login, in game.
