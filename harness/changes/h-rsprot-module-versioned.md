---
slug: h-rsprot-module-versioned
track: harness
priority: P2
---
# The android RSProt module is a commit, and the build keys on it: no staged-only clone, no evidence patch, no image inspection

The user's word (2026-12-24): add every optimization seen while watching the 243 runs. The osrs-243-android module lives as staged-but-uncommitted files in ~/src/rsprot-243 (a clone of blurite/rsprot at e780c513), carried between runs as evidence/fork-revision-243/rsprot.patch (200 KB); tracks/fork/build/build.sh copies the server repo's .m2-rsprot into the build, an unversioned binary the build key does not name. So QA run 598 had to git apply --check -R the patch and docker run into image or:413083a17fdb… to find which module the server was built with. Make the module a commit (a branch per revision in a repo the harness owns, e.g. a fork of blurite/rsprot or the client repo, where client-reverse-archive-243's generator writes), publish .m2-rsprot from that commit by the fork track, and put the commit in the fork build's key and in the up's report, so a run or QA reads the module's commit instead of inspecting an image. Done when the 243 build's key names the module commit, .m2-rsprot is published from it by a track command, and rsprot.patch is no longer an input.

## One RSProt repo for every revision's module, not a clone per revision
Seen next (2026-12-24): there are three RSProt clones, ~/src/rsprot (4ec57fd7), ~/src/rsprot-242 (fa35a113) and ~/src/rsprot-243 (135e5490, the 243 module now committed locally, on no remote), and QA run 598 globbed ~/src/rsprot*/protocol/osrs-242/osrs-242-android to find the 242 module to compare with. Keep one RSProt repo the harness owns, with a branch per revision's android module (pushed, so it survives a lost checkout), worktrees made from it by the fork track as needed, and hd.yaml or the fork track naming it; the per-revision clones go.

## Correction to the section above
Correction (the driver, same evening): ~/src/rsprot-242 and ~/src/rsprot-243 are not separate clones but worktrees of ~/src/rsprot on local branches android/242 (fa35a113) and android/243 (135e5490); the 243 module is now committed there. What remains: those branches are on no remote (origin is blurite/rsprot), and nothing names where a revision's module lives, so QA globbed ~/src/rsprot*. Push the android/<rev> branches to a remote the harness owns, and have the fork track (or hd.yaml) name the repo and branch per revision, the commit in the build key as above.
