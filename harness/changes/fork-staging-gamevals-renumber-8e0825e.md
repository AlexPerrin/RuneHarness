---
slug: fork-staging-gamevals-renumber-8e0825e
track: fork
priority: P2
---
# Staging gameval ids collide with upstream main 8e0825edb: 144 rows/tables renumber

Run 601 (fork-varp6240-npc-op-varbits): gamevals.py check on candidate a7aa73749bd1 (head ffa30243b merged onto fork/staging) fails with 144 collisions, none from the head (it touches only Hans.kt and LumbridgeAdvisors.kt): ids on fork/staging that upstream main 8e0825edb (2026-12-23, not yet in staging) took under other names, e.g. dbtable.herbiboar_fossils = 65499 (staging content/skills/hunter gamevals.toml, 8dff9efee) vs dbtable.fletching_attaching = 65499 (upstream Fletching #262, 1d29dd5e4); dbrow.hunter_crab_trap_* / hunter_rumour_* 63809..63816 vs upstream dbrow.didyouknow_*; 134 dbrow, 10 dbtable in all (list: state/fork-varp6240-npc-op-varbits/gate-a7aa73749bd1.log lines 130+). Upstream main never renumbers, so staging's heads renumber: set each to -1, gamevals.py assign, land on staging. Done when gamevals.py check passes on a candidate of a head with no gameval lines of its own on staging.
