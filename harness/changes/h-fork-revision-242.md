---
slug: h-fork-revision-242
track: harness
priority: P2
---
# The fork track's stack hardcodes revision 241

Run 414 (2026-11-09): staging moves to rev 242 (fork-staging-merges-main-242, upstream main fccf79f82). tracks/fork names 241 where the server's revision belongs: track.sh:123 the RSProx config 'revision: 241' every up writes, server/jav_config.ws.template:68 'param=25=241' (the client revision the jav_config serves), track.sh:46 live_image=osrs-openrune:241 and server/docker-compose.yml:8 'image: osrs-openrune:241'. A 242 server served with these makes the up's desktops and the live stack's jav_config claim 241. Done when the revision comes from the tree being run (game.example.yml / game.yml 'revision:' of or:<T>, or the rsprot module in its libs.versions.toml), not a literal, and an up of a 242 tree logs its desktops in.
