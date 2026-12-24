---
slug: fork-hunter-dbrow-renumber-upstream
track: fork
priority: P2
feature: feat/hunter
---
# Hunter dbrow ids on staging collide with upstream main's bot dbrows: renumber

Upstream main (d6a8f8bde) now holds dbrow ids 63821..63850 as bot_outfit_* / bot_spawn_* (e.g. 63821 bot_outfit_hardcore_ironman, 63850 bot_spawn_rimmington_mine). feat/hunter (on fork/staging, dev/hunter-feat-pr, dev/pr-feat-hunter-fork) holds the same ids as hunter_impling_rules .. hunter_net_trap_swamp. gamevals.py check on any candidate merged onto staging fails with ~30 lines 'dbrow.hunter_* = 638xx is dbrow.bot_* on upstream main, which had it first' (state/fork-friend-add-updates-list/gate-ecb89c139683.log), so every fork change's gate fails gamevals. Fix: in the hunter feature set those dbrow ids to -1, run tracks/fork/server/gamevals.py assign, update every reference, push so staging carries the renumbered rows. Done when gamevals.py check passes on a staging candidate.
