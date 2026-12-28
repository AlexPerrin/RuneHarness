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

0. The definition of done, on the copy: the server's is 8,373 units (3,127 dialogues and 514 shops, 245 of them with
   official recordings of their option; 4,391 other recorded options; the cache's 341 quests, bosses, skills and minigames,
   none yet split into parts), 54 done (dialogue 30, shop 24). Its dialogues generate 14,554 scenarios, 4,052 whole (707
   dialogues wholly); a run completes the rest: a section that starts from a state or another act 8,524, a condition whose
   cases say more than a line 754, an NPC with no Talk-to 464, a random pick that branches 230, an interface that is no
   shop of the definition 203, one-of-a-kind ends 167, returns nothing resolves 142, a loosely named item received 15, the
   members notice 2, an item given 1. Its gaps (`hd progress fork --gaps`): filed 22, build 611, place 242, steps 1,945,
   source 5,490; nothing is left to measure without a run. `hd measure` filed 56 units in two batches: 25 passed on live
   and closed with no run (9 dialogues, 16 shops); of those refused, 6 were built and landed by one dev run each, 4 were
   closed as not Talk-to scenarios, and the rest are in dev runs or wait for one. Two of them (Nulodion, Wizard Grayzag)
   hold frozen steps that play a condition's cases in sequence, written before conditions were read as cases: their dev
   corrects them by a question. Eight are shops, several behind a quest: the shop generator knows no requirement. Of 5,661
   sections outside the Standard dialogue, 24 are headed by another option of the NPC and generated; 301 are headed
   "Using <item> on", the next rule by size (it needs the item in the inventory); the rest name a state. The client's is
   1,730 units, 1,607 measured true (92.9%): 1,252 API methods by the probe (1,175 pass, 71 unreached, 5 skipped, 1
   mismatch), 263 packets, 15 zone sub-prots, 90 core and 110 Plugin Hub plugins.
   Tried on the copy: Aemilia and Antonius filed by unit, built in one run each and matching their recordings (3127, 1098);
   the probe in a client `land.py --check` (the report kept for the tree). Metla filed by unit with the return and shop rules: three whole scenarios, one run, no question, its dialogue and
   its shop made true by one landing (13 done). Sandbox only: a client landing measuring its definition again; the
   inventory read of the dialogue generator. The inventory read passes for an item the account already held.
   Not built: a plugin's `runs` measured by a program; scenarios from a recorded option that is neither Talk-to nor Trade
   (the recording comparison reads interfaces, inventories, scripts and sounds, so a door, a ladder or a tree would pass
   almost anything: it needs what moved and what the scene shows compared too);
   the fetch and decoding of a newly shared recording into the folder; the comparison beyond the first window (the
   dialogue's later pages, a purchase); quests, bosses, skills and minigames split into units with scenarios; a replay of
   done units after an upstream merge writing progress back; the probe only for a tree that changes the host or native code.

1. `~/.cache/openrune-check/rsprot` (by version) is filled by hand: a new one answers 75.
2. The live client's build
   in `state/client/` and the live key pair in `state/key` are copies made by hand from v9, until the client's first deploy. The steps
   of a revision bump are v9's: `git show 166dd79d:tracks/fork/track.md`.
4. The client's criteria are mostly judged where the server's are replayed. A release's device run is `client_replay.py
   --release`; a client change still has no generator and few scenarios: what a plugin shows on the device is the next to script.
5. Clean-up of what no open change, live tree or live run names; goals; a release published for real.
7. `hd show <slug> plan` has no brief of
   its own (`harness/brief/plan.md`): planning a goal has never run on v10.
8. A session started before a change to `.claude/agents/` keeps the old definitions: the definitions hold only what an agent
   may never do, so a changed procedure (`harness/brief/`) reaches the next run at once, a changed never-list at the next
   orchestrator.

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
1. **The fork's step.** 36 changes landed, live is staging, 21453fe1f. Five changes land one at a time, as one batch shares its accounts
   (`h-replay-shares-accounts`, with its judge): fork-mobile-run-orb, stonecutter-metla-talk, varrock-ferrnook-talk,
   varrock-thessalia-makeover, zanaris-fairy-chef-talk. The orchestrator holds them until client-api-probe-self-setup has had its
   two runs on live, as each landing restarts live under it (`h-deploy-under-client-replay`): deploy nothing to live before that.
   shop-gaius-two-handed-shop and fork-lumbridge-guide-monster-advice-crash wait for a dev run for their conflicts. The step ends when
   the five are live or with a dev.
2. **The first library landing.** `central-sign-in-survives-restart` (P1, the user's own request, its dev run live) is the first change to land through
   `stack.lock`. Until it is live, a restart of live leaves an app that was signed in on LoginIndex 30 without end; clearing the app's
   data and signing in again with the same name and password helps. After it: a mobile signed in before a restart needs Play Now alone.
3. **The login crash.** `client-login-loading-double-free` (P1, the user's word) waits for a run slot. One start in nine of the resumed phone
   died there too, its log not kept.
4. **Upstream main** is refused on the merge by three of its own new tests that pass alone: `fork-staging-merges-main-643` (P2).
5. **The definition on the real repos.** Both are written: the client's 1,607 of 1,730, the server's 39 of 8,373 at the last count. Play a small batch of
   what live already handles (`hd progress fork --gaps`: 27 units): `hd measure fork --limit <n>`; on the copy about half passed with no run.
6. **The orchestrator's supervisor** still runs the `orchestrator.sh` it started with, which puts a restarted session under a 3 GB limit that the
   user does not want: started again from the script once `hd` shows no live run and the user agrees.
7. **The end.** Each item of "Not built" becomes a change of the harness track or goes, the page is revised from the docs, this file is removed.

Waiting on the user: the card `content/lab-v10-notes` (a comment on pr-lab#5: approve, hold or close); a backup of the live
server's database and keys, offered and not answered. RSProt's fork (`~/src/rsprot`) is not in `hd.yaml`: it has no check of ours yet.

How to work here: v10's branch and `main` are pushed together (`git push origin v10:main v10`) once `./check` passes, then
`python3 harness/land.py --deploy harness` from `~/RuneHarness`, whose checkout also holds the local commits of `changes/`. The machine is
remote and the user away: no build outside `land.py` or `room.build`, one trial phone at a time and none with Windows near 1 GB free, no memory limits, and WSL, Docker and tailscaled are
never restarted. The orchestrator's session and the driver's are not ours to stop; what they should know goes by message.

Clans and friends chat go on, on the fork alone: neither has a `feature:`, so neither has a card, until the user's word.

The probe's prepared report is `evidence/client-api/api-probe.tsv` of the main checkout: the first client landing inherits its
passes, and `hd define client` reads it until then.
