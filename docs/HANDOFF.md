# Hand-off: v10

The harness runs from `main` in the main checkout, `~/RuneHarness`; `hd.yaml`'s `drives` names the tracks it has taken over from v9,
whose state is kept in `state/v9`. Nothing drives a track not named there. Read docs/PROBLEM.md, docs/REQUIREMENTS.md and
docs/ARCHITECTURE.md; `./check` runs every test (about 10 s), over throwaway repos with a fake test server, client and GitHub.

## Built and tested in the sandbox

The next step, criteria frozen before code (`hd criteria`, the generators at filing), marks, landing (killed before and after
every step, two at once, live moving under it, a conflict replayed, upstream, a revert), custom ids, scenario replay, runs and
the hook, packages with standing criteria, cards, approval and publish.

A change is one dev run from its definition to a commit marked ready; a qa run judges only a criterion that says why no program
can show it. docs/PROCEDURES.md holds every step, the logged runs and the register of what is still done twice or by an agent.

`stack/server.py` ran beside v9's live server: config, sign-in, both worlds, the revision handshake, resume, down;
and `stack/desktop.py` two desktops on it, a member and an administrator, driven through the devtools bridge and by
`verify.py`'s replay.

On a private copy of the server repo (`~/src/openrune-copy`: bare folders as remotes, `. env` points `hd` and `land.py` at it) a
change to Hans's greeting went from `hd new` to landed and deployed: refused by its scenario with the wrong words, passed with
the right ones (11.5 min a new tree, its replay included), pushed, and running on `server-of-deploy-try`, whose accounts were
kept. `server.py deploy` also put back what ran when the new server died at boot and when the deploy itself was killed.

`stack/mobile.py` logged our APK in on such a server and played the same scenario. On a mobile `interact_npc` answers "invoked" and
does nothing for an NPC that is not on screen (the client's `menuAction`): a mobile scenario starts beside its target.

The live server's change of hands ran on a copy: `pg_basebackup` of its database into the volume `server-of-<name>`, v9's `key/` and
`token/` files in `state/stack/<name>/`, then `server.py deploy`: 43 s, its 78 accounts there, a desktop logged in.

v9's refusals of December, given to v10: an id past the client's limit and upstream's Vorkath ids (which took a dev run) are
renumbered at the landing; the formatting failure of server-world-switcher was Maven's 429 in CI, which v10 answers with 75.

The server's `./check` ran on real trees: it refuses ffa30243b (symbols) and 4436be2a5 (boot), and passes trees
0e3de57af6d7 (its four failures are upstream's), 4e9f9f6c6311 and 4ccfe04a1569. Three older trees qa passed are refused for
`mesanim.scared` alone, and 76c29530c33b for LevelUpGuideTest, a defect of its own that 768c98b13 fixes.

The client's copy (`~/src/client-copy`: `origin.git` its remote; the copy's hd.yaml drives it beside the server's) holds the client's
`./check` on its `main`: lint, build, privacy, apk, 5.5 min on a clean tree, each stage seen to refuse a broken input. `land.py`
runs it and then `stack/client_replay.py`, the APK on a mobile of its own on `server-of-deploy-try`. A release is a card
(`releases: true` on the repo), proven on the fake GitHub alone.

`harness/kpi.py` (with `. env` of a copy) prints each run's minutes, tokens and validation calls and each change's failures by
the layer that found them; `state/steps.jsonl` holds each check and replay the landings ran.

## Not built

Each gap is a change of the harness track at P3, below what runs now (`hold: P2`): h-define-plugin-runs, h-scenarios-from-other-options,
h-recordings-fetched, h-ab-beyond-first-window, h-units-of-quests-split, h-done-units-replayed-after-merge, h-probe-only-when-it-can-change,
h-dialogue-generator-next-rules, h-check-keeps-rsprot, h-revision-bump-steps, h-worktrees-nothing-names, h-plan-brief. What is no change of ours:
a release published for real, on the user's yes to its card.

Run on the lab with real sessions: dependent changes from definition to `staging-v10`, upstream main landed with no run, the
orchestrator killed under a dev run and replaced, a package approved and published as AlexPerrin/pr-lab#5, a wrong commit
failed by qa and fixed, a conflict refused at the landing, resolved by a dev and replayed at the next. Never run yet: a
maintainer's comment through `hd triage`; `driver.sh`.

## The cutover: where the next session starts

The one page for a reader outside the repo is the artifact "RuneHarness v10" (https://claude.ai/artifact/RwXcnfb2Vt3vKvYg8wwYXN):
the problem, the pyramid, the architecture, the procedure trees and the comparison with v9. It replaces the artifacts "v10
Proposal" and "v10 Architecture"; these docs stay the source of truth, and the page is revised from them.

Done: steps 1 to 6 (the copy quiet, the lab, the server beside v9, the client's `./check`, v9's open changes brought in, the live
server's change of hands) and every track in `drives` on the user's yes. What stays of them:
- `pr-release-243.3-v0.1.3-client`, the held card of the copy (`~/src/openrune-copy`), is never published.
- v9's container `osrs-openrune` and its volume `osrs-openrune_openrune-pgdata` are kept, stopped, as the way back: never started while
  `server-of-live` runs. v9's state is `state/v9`.
- The live server's keys, `state/stack/live` and `state/key`, are private and have no copy elsewhere; its database has no backup.

What is left, in order. Read the facts first: `python3 harness/hd.py` from `~/RuneHarness`, and
`tmux capture-pane -p -t '=rune-orchestrator-RuneHarness:'` for what the orchestrator is at.
1 to 6 are done: the fork's landings, the first library landing (a sign-in outlives a restart), the login crash (client 95dad2f), upstream
main (fe87af638 in live), the first units of the definition (52 of the server's 8,373 done, the client's 1,607 of 1,730), and the orchestrator,
which runs the current `orchestrator.sh` since 2026-12-27 22:11 with no memory limit and has the notes of the one before it. What they leave goes on as
ordinary changes in `hd`; `hd measure fork --limit <n>` files more of the 19 units live already handles. No card carries the login crash's fix to a
release: that is the user's word. One phone at a time is still a convention the orchestrator tells its runs (`flock state/phone.lock`), not code.

**The three sessions start again with Remote Control** (the user, 2026-12-27; both scripts have it since 81931945). The orchestrator was asked to
start nothing new and to say when nothing of its runs. Where this stands is read, not assumed: a session whose `ps -o args` shows
`--remote-control` is the new one.
- Orchestrator: no `live` line in `hd`, no `land.py`. Its supervisor (the pane's pid of tmux `rune-orchestrator-RuneHarness`) is ended first, as it
  holds the old script and would start the successor from it; then its claude. Then
  `tmux new-session -d -s rune-orchestrator-RuneHarness -c ~/RuneHarness ~/RuneHarness/harness/orchestrator.sh`.
- Driver: its claude is the pane's pid of `rune-driver-RuneHarness`, and is ended with nothing typed in its prompt. Then
  `tmux new-session -d -s rune-driver-RuneHarness -c ~/RuneHarness ~/RuneHarness/harness/driver.sh`.
- The cutover's session:
  `tmux new-session -d -s rune-cutover -c ~/RuneHarness/.worktrees/v10 claude --remote-control "v10 cutover" "<the user's prompt for step 7>"`. The old one
  is closed by the user; two never work at once.
- What the new orchestrator is told, as `hd` does not show it: a run's mobile replay or `--check` goes under
  `flock state/phone.lock flock -s state/stack/live.lock`, a fork landing whose scenarios use a phone under `flock state/phone.lock` alone, as its
  deploy takes `live.lock` for itself and an outer shared hold would block it for ever (server-clan-channels: read `on` in its criteria.json
  before its landing); the card of `fix/concurrent-transactions` is shown to the user and published only on their own approval;
  server-clan-channels has no `feature:` and no card until the user's word, and its waits of 7 and 90 days (acc-15, acc-15a) and 501st member
  (acc-18) were read from code, never played; no run searches from `/` or `/mnt` (h-search-crosses-windows). Due: the landing of
  server-clan-channels (148e3d4) and the judge of pr-fix-concurrent-transactions-fork (b3a5ed6).
- Each is done when it answers and its transcript holds `/remote-control is active`; the new orchestrator is given the notes of the one before it.

7. **The end.** The items of "Not built" are filed. What is left:
   - The page (slug c9f85c1d-dacd-4294-b285-1d2b1951f1ad) is revised with `edit_version`, its look kept: the line of its state (date, `main`, tests, what it drives); the
     register's mobile sign-in item (closed) and, in section 2, `./check` failures found; section 3's gap table (`hd progress fork --gaps`), the disk
     and emulator hygiene of ARCHITECTURE "Stack"; section 5's "running from main today", lines of code (`wc -l harness/*.py stack/*.py`) and the
     rows "not yet measured" (`harness/kpi.py`); section 6, where the cutover's steps are done and "v10 has never driven a real repository" goes.
   - This file is removed, with what names it: CLAUDE.md, README.md, the other docs. What must outlive it goes to its owner first (the way to work
     on this machine, the keys with no copy, v9's container and volume, the clans' hold).

Waiting on the user, none of it blocking: client-varp6240-ops-visible-live (with the driver: close, recommended, or more). The two world-list
changes, a question `hd` does not show: recommended, h-mobile-picked-world-start-hang takes the checks of h-mobile-world-switcher-loading into its
done-when (on a mobile the switcher lists 255 and 256, hop_world logs the account in on 256, a desktop's switcher still lists them) and the
latter is closed; or both stay, the switcher's waiting for the other. Their shared cause (param 17 as https in `stack/server.py` jav_config) has
evidence for the start hang and is only likely for the switcher. The user wants no
backup of the live server's database and keys. The fix of fork-staging-merges-main-643 (an engine list shared by every inventory, which could
delete another item) is prepared for OpenRune as the feature `fix/concurrent-transactions`: its card waits for the user's approval. The user does not operate the clients: an agent does any client step.
RSProt's fork (`~/src/rsprot`) is not in `hd.yaml`: it has no check of ours yet.

How to work here: v10's branch and `main` are pushed together (`git push origin v10:main v10`) once `./check` passes, then
`python3 harness/land.py --deploy harness` from `~/RuneHarness`, whose checkout also holds the local commits of `changes/`. The machine is
remote and the user away: no build outside `land.py` or `room.build`, one trial phone at a time and none with Windows near 1 GB free, no memory limits, and WSL, Docker and tailscaled are
never restarted. The orchestrator's session and the driver's are not ours to stop; what they should know goes by message.

Clans and friends chat go on, on the fork alone: neither has a `feature:`, so neither has a card, until the user's word.

The probe's prepared report is `evidence/client-api/api-probe.tsv` of the main checkout: the first client landing inherits its
passes, and `hd define client` reads it until then.
