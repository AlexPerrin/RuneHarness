# Hand-off: v10

This branch, `v10`, is the harness that replaces v9. v9 runs from `main` in the main checkout and drives every product repo.
Work here only in this worktree; `hd.yaml`'s `drives` keeps v10 off v9's repos. Read docs/PROBLEM.md, docs/REQUIREMENTS.md and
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

0. The definition of done, on the copy: the server's is 8,364 units (3,127 dialogues and 514 shops, 245 of them with
   official recordings of their option and so a place to start; 4,391 other recorded options; the cache's 332 quests,
   bosses, skills and minigames, none yet split into parts), 29 done. Its dialogues generate 14,554 scenarios, 4,052 whole
   (707 dialogues wholly); a run completes the rest: a section that starts from a state or another act 8,524, a condition
   whose cases say more than a line 754, an NPC with no Talk-to 464, a random pick that branches 230, an interface that is
   no shop of the definition 203, one-of-a-kind ends 167, returns nothing resolves 142, a loosely named item received 15,
   the members notice 2, an item given 1. Its gaps: measure 39, build 612, place 242, steps 1,952, source 5,490; 44 units
   were filed by `hd measure` on the copy before conditions were read as cases. The first `hd measure` of 12 units, filed while a mere mention in code
   still counted as a handler, passed 1 on live (the one with a handler) and refused 11; five of those are held on the copy,
   their scenarios being overhead lines, random picks or a quest's state. Of 5,661 sections outside the Standard dialogue, 24
   are headed by another option of the NPC and generated; 301 are headed "Using <item> on", the next rule by size (it
   needs the item in the inventory); the rest name a state. The client's is 1,730 units, 1,607 measured true (92.9%): 1,252
   API methods by the probe (1,175 pass, 71 unreached, 5 skipped, 1 mismatch), 263 packets, 15 zone sub-prots, 90 core and
   110 Plugin Hub plugins.
   Tried on the copy: Aemilia and Antonius filed by unit, built in one run each and matching their recordings (3127, 1098);
   the probe in a client `land.py --check` (the report kept for the tree). Metla filed by unit with the return and shop rules: three whole scenarios, one run, no question, its dialogue and
   its shop made true by one landing (13 done). Sandbox only: a client landing measuring its definition again; the
   inventory read of the dialogue generator. The inventory read passes for an item the account already held.
   Not built: a plugin's `runs` measured by a program; scenarios from a recorded option that is neither Talk-to nor Trade;
   the fetch and decoding of a newly shared recording into the folder; the comparison beyond the first window (the
   dialogue's later pages, a purchase); quests, bosses, skills and minigames split into units with scenarios; a replay of
   done units after an upstream merge writing progress back; the probe only for a tree that changes the host or native code.

1. `local/checks` (pushed to the server fork, not in staging): its merge into staging with a `stack.lock`, and the filling of
   `~/.cache/openrune-check` (RSProt by version, FileStore and Central by commit), without which `./check` answers 75.
2. The client's `./check` is in the copy alone: at the cutover it is a commit of the client repo's `main`. The live client's build
   in `state/client/` and the live key pair in `state/key` are copies made by hand from v9; a client landing is to leave its build
   there. `tracks/client/track.md` is v10's; the scripts beside it, `tracks/central`, `filestore` and `tracks/fork/track.sh` are v9's.
   The steps of a revision bump are in v9's `tracks/fork/track.md`.
3. Libraries: landing a Central or FileStore change through `stack.lock`; `land.py` refuses them.
4. The client's criteria are mostly judged where the server's are replayed. A release's device run is `client_replay.py
   --release`; a client change still has no generator and few scenarios: what a plugin shows on the device is the next to script.
   At the cutover the real client repo takes what the copy holds: telemetry off, the release named by OSRS build, the APK read for
   keys, and `./check` itself. `tracks/central` and `tracks/filestore` rules in v10's commands.
5. Clean-up of what no open change, live tree or live run names; goals; a release published for real.
6. The move of v9's open changes into `changes/`.
7. Three skills (dupes, pr-text, probe) still speak of v9. `hd show <slug> plan` has no brief of
   its own (`harness/brief/plan.md`): planning a goal has never run on v10.
8. A session started before a change to `.claude/agents/` keeps the old definitions: the definitions hold only what an agent
   may never do, so a changed procedure (`harness/brief/`) reaches the next run at once, a changed never-list at the next
   orchestrator.

Run on the lab with real sessions: dependent changes from definition to `staging-v10`, upstream main landed with no run, the
orchestrator killed under a dev run and replaced, a package approved and published as AlexPerrin/pr-lab#5, a wrong commit
failed by qa and fixed, a conflict refused at the landing, resolved by a dev and replayed at the next. Never run yet: a
maintainer's comment through `hd triage`; `driver.sh`.

## Known defects, each to be filed as a harness change at the cutover

- `mobile_login.Login` names a mobile's account from a sha1, and Central answers 401 to every name tried that holds `a55`: such
  a run never signs in. Derive the name from an alphabet that spells nothing.
- `mobile_login` waits without end on a screen it does not know (Chrome's first-run page): every wait must end on a fact.

## Before the cutover, end to end

0. The probe's prepared report is `evidence/client-api/api-probe.tsv` of the main checkout, where v10 runs from after the
   cutover: the first client landing inherits its passes, and `hd define client` reads it until then. Nothing is copied.
1. The lab, with real sessions: a change from `hd new` to a published PR on AlexPerrin/pr-lab, the orchestrator killed midway.
2. The server beside v9, not driven: `land.py --check` of v9's real changes on the copy.
3. The live server's change of hands: v9's stopped, its database volume copied to the volume `server-of-live`, `state/live/key` and
   `state/live/token` to `state/stack/live/`, then `land.py --deploy fork`.
4. One track at a time: add it to `drives` here as it leaves v9's hd.yaml.
