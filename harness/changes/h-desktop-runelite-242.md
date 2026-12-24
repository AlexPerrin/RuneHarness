---
slug: h-desktop-runelite-242
track: harness
priority: P2
deps:
- central-242-login-rsa-block-fits
---
# Fork desktops run a 241 RuneLite: a 242 tree's up never logs in

Run 452 (qa fork-staging-merges-main-242, 2026-11-11): tracks/fork/track.sh up of or:fb58e1624aa3 (game.yml revision 242) starts the server (log 'Revision: 242') and desktop 1, whose RuneLite 1.13.2 client gets 'Unexpected Js5 server response: CLIENT_OUT_OF_DATE' from the server on every JS5 connect (state/fork-staging-merges-main-242/desktop1.log, 'error_game_js5connect_outofdate'), stays at gameState UNKNOWN and never logs in; desktop_login.py waits forever and the up never returns. Cause: track.sh:125 writes a literal 'runelite_bootstrap_commithash: e617bef1a7f5c39fbe8768994d27d638941efd5d' (a 241 RuneLite) into every desktop's proxy-targets.yaml, beside the tree's 'revision: $rev' (h-fork-revision-242 made only the revision follow the tree), and the template keeps the 241 RuneLite jars it verified once. Same for fork-hunter-synth-telegrab-cast-id's up (desktop 2, revision 242). Done when the RuneLite the desktops run follows the served tree's revision (a 242 RuneLite bootstrap for a 242 tree, 241's for 241, the template holding each), and an up of a 242 tree logs its desktops in and returns; the devtools plugin jar loads on it. A failed login should also end the up (FAILED) rather than wait without end.
