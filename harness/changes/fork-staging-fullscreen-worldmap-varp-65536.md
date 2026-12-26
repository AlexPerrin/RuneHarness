---
slug: fork-staging-fullscreen-worldmap-varp-65536
track: fork
priority: P2
---
# Staging pins varp.fullscreen_worldmap at 65536, upstream main renumbered it to 65407 (#636, e197945f5)

Run 661 (fork-android-rsprot-243-extinfo-blocks): gamevals.py check fails on fork/staging 98c867170 itself (and so on every candidate merged onto it): 'varp.fullscreen_worldmap = 65536 is the unsigned short -1 the client reads as no id'. .data/gamevals/varp.rscm line 35 on staging is fullscreen_worldmap=65536 (upstream 6f1b4ca15 'Added Worldmap'); upstream main fixed it to 65407 in e197945f5 'Fix fullscreen world map varp ID (#636)', not yet on staging. gamevals.py check passes on upstream main e69cbfb88. Done when staging carries e197945f5 (or 65407) and gamevals.py check passes on fork/staging.
