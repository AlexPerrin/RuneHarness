---
slug: h-desktop-runelite-243
track: harness
priority: P2
---
# Fork desktops have no RuneLite or RSProx for revision 243: a 243 tree's up starts no desktop

Run 584 (dev fork-revision-243, 2026-12-25): tracks/fork/track.sh up fork-revision-243 1 of or:d0c2e6ebe025 boots the server ('Server ready ... revision 243 | clients: Desktop, Android', evidence/fork-revision-243/boot-243.log), then stops at 'no RuneLite for client revision 243: add its static.runelite.net commit to runelite() in tracks/fork/track.sh'. runelite() (track.sh:103) knows 241 and 242 only. RuneLite releases for game revision 243 (archive.rsprox.net/runelite/index.json): 1.13.8, 1.13.9, 1.13.10; static.runelite.net commits: 9fb07a7cc80fc1d746ae0d0b3134c2adeb4d8e72 (Release 1.13.8), 0391bbd698edb1582494e02bd494075dcabb2f55 (1.13.9), 3607010f98483ce274c7314324b2243233726bf2 (1.13.10). The pinned RSProx rsprox_commit f1081e91 (track.sh:102) has protocol/osrs-242 as its newest OSRS module; blurite/rsprox master (95bc1dd5) has protocol/osrs-243. Done when runelite() names a 243 RuneLite, the desktops' RSProx carries osrs-243 (still osrs-241/242 for the other trees), and an up of a 243 tree logs its desktop in and returns, with 242 trees' ups unchanged.
