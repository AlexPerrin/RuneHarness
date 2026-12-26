---
slug: h-gate-pr-candidate-merges-staged-deps
track: harness
priority: P2
---
# The gate's PR candidate merges deps already landed on staging and needed only there

hd.py cmd_gate (PR_TCOMMIT) merges every same-track dep not on upstream main, also one landed on staging that the change needs only there: fork-friend-add-updates-list's dep fork-hunter-dbrow-renumber-upstream (c45667f31) conflicts with upstream main d91e50c8d in 3 hunter/crafting files, so ci failed though the head 36b1fcfe9 merges clean (ask on that change, ci waived 2026-12-25). Members seeded before track.md marked the package criteria upstream (fork-friend-add-updates-list, server-world-switcher) also still carry them. Done when a member change's gate is not failed by a dep its PR candidate does not need, and no member change carries package-only criteria, with a test.

## alert 135 fault 764 (×1, first 2026-12-25T21:53:39+00:00)
hd gate's PR candidate (hd.py cmd_gate, PR_TCOMMIT) merges every same-track dep not on upstream main, also one already landed on staging and needed only there. fork-friend-add-updates-list has dep fork-hunter-dbrow-renumber-upstream (c45667f31, feat/hunter, in staging, needed only for staging's gamevals check). That dep conflicts with upstream main d91e50c8d in 3 hunter/crafting files, so ci fails although the change's own head 36b1fcfe9 merges clean (git merge-tree). The change also still carries the package-only (upstream) seed criteria, as does server-world-switcher; member changes seeded since do not.
