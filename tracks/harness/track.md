# Harness track

Changes to this repo. The pass creates your worktree `.worktrees/<slug>` on branch `harness/<slug>` from the live
branch; the dev ref stays local. A test per requirement touched; decide.py is tested over ledger snapshots, never
fakes. Run `python3 -m unittest discover -s tests` and `bash tracks/harness/replay.sh` (writing replay.md if it differs) yourself, commit, then `hd submit <slug>`: the pass gates the
candidate (tests, replay) and ships it by fast-forward of the live branch.

The replay runs the candidate's `hd tick --dry-run --offline` over a snapshot of the live ledger against its base's
(the candidate's merge base with the live branch, with the live definitions on both sides), so only the change's own
effect shows. A change that must plan differently (a new guard, a changed reason text) writes
`evidence/<slug>/replay.md` saying what differs and why; the replay then passes with that note. The replay is
deterministic (the ledger brought to rest, the definitions and HD_ROOT frozen once: docs/ARCHITECTURE.md §9), so a
replay failure handed back is answered by replay.md or a new head: `hd submit` refuses the same head unexplained.

## Seed criteria
- tests  | the suite passes at the candidate | script: python3 -m unittest discover -s tests
- replay | the candidate pass over a snapshot of the live ledger plans what the live pass plans, or evidence/<slug>/replay.md explains the difference | script: bash tracks/harness/replay.sh
- fork-tools | the fork track's scripts pass their suite | script: python3 -m unittest tracks/fork/server/test_tools.py
- client-tools | the client track's scripts pass their suite | script: python3 -m unittest tracks/client/test_track.py
