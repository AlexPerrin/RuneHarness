---
slug: fork-hunter-dbrow-renumber-charter-guam
track: fork
priority: P2
feature: feat/hunter
---
# Hunter dbrows 63739 and 63797 on staging collide with upstream main's charter_fares and herblore_ground_guam_tar: renumber

Every fork gate's gamevals check fails on staging candidates (state/fork-mesanim-scared-missing/gate-610486080025.log): dbrow.hunter_custom_fur_polar_legs = 63739 is dbrow.charter_fares on upstream main, and dbrow.hunter_rumour_spotted_kebbit = 63797 is dbrow.herblore_ground_guam_tar on upstream main, which had them first. Fix in the hunter feature: set those dbrow ids to -1, run tracks/fork/server/gamevals.py assign, update every reference, push so staging carries the renumbered rows. Done when gamevals.py check passes on a staging candidate.
