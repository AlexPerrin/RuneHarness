# Hand-off: v10

This branch, `v10`, is the harness that replaces v9. v9 runs from `main` in the main checkout and drives every product repo.
Work here only in this worktree; `hd.yaml`'s `drives` keeps v10 off v9's repos. Read docs/PROBLEM.md, docs/PRD.md and
docs/ARCHITECTURE.md; `./check` runs every test (about 10 s), over throwaway repos with a fake test server, client and GitHub.

## Built and tested in the sandbox

The next step, marks, landing (killed before and after every step, two at once, live moving under it, a conflict
replayed, upstream, a revert), custom ids, scenario replay, runs and the hook, packages, cards, approval and publish.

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

## Not built

1. `local/checks` (pushed to the server fork, not in staging): its merge into staging with a `stack.lock`, and the filling of
   `~/.cache/openrune-check` (RSProt by version, FileStore and Central by commit), without which `./check` answers 75.
2. `stack/`: a server for a run to play on by hand. The live client's build in `state/client/` (client.apk, devtools.jar,
   devtools-desktop.jar) and the live key pair in `state/key` are copies made by hand from v9: the client's check is to leave the
   first there. `tracks/*` still
   holds v9's scripts, which call commands v10 does not have (`hd job`, `own`, `step`, `candidate`, `stack`).
3. Libraries: landing a Central or FileStore change through `stack.lock`; `land.py` refuses them.
4. The client's `./check` and bring-up in its own repo. `tracks/*/track.md` as v10's standing criteria.
5. Clean-up of what no open change, live tree or live run names; goals; client releases as cards; the KPI script.
6. The move of v9's open changes into `changes/`.
7. docs/PROBLEM.md, docs/ACCEPTANCE.json and five skills (accuracy, dupes, pr-text, probe, qa-server) still speak of v9.

Run on the lab with real sessions: dependent changes from definition to `staging-v10`, upstream main landed with no run, the
orchestrator killed under a dev run and replaced, a package approved and published as AlexPerrin/pr-lab#5, a wrong commit
failed by qa and fixed, a conflict refused at the landing, resolved by a dev and replayed at the next. Never run yet: a
maintainer's comment through `hd triage`; `driver.sh`.

## Before the cutover, end to end

1. The lab, with real sessions: a change from `hd new` to a published PR on AlexPerrin/pr-lab, the orchestrator killed midway.
2. The server beside v9, not driven: `land.py --check` of v9's real changes on the copy.
3. The live server's change of hands: v9's stopped, its database volume copied to the volume `server-of-live`, `state/live/key` and
   `state/live/token` to `state/stack/live/`, then `land.py --deploy fork`.
4. One track at a time: add it to `drives` here as it leaves v9's hd.yaml.
