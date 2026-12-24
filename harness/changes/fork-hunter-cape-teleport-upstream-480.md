---
slug: fork-hunter-cape-teleport-upstream-480
track: fork
priority: P2
deps:
- fork-staging-merges-main-242
feature: feat/hunter
---
# Hunter's HunterCapeScript binds onOpWorn3 on the hunter cape that upstream #480's SkillcapeTeleportScript already binds: the server does not boot

The candidate build of fork-hunter-synth-telegrab-cast-id (T ce8d58b037b9, head 6efa2cf) stops at startup (state/fork-hunter-synth-telegrab-cast-id/failed-up.log): IllegalStateException: Event with id already registered: id=9948, type=WornObjEvents$Op3, at SkillcapeTeleportScript.bindWornOp (content/travel/skillcape-teleports, upstream main ab9c1d322 'Transportation (#480)'). content/skills/hunter HunterCapeScript.kt:23 binds onOpWorn3(cape) { teleportMenu() } on obj.skillcape_hunting(_trimmed); upstream's SkillcapeTeleportTable already holds the hunter cape teleports (Hunter Guild, Feldip, Wilderness hunter area, carnivorous chinchompas). Theirs wins: drop the Hunter feature's cape teleport binding (and its now-unused enum/varps if nothing else reads them), keep the rest of HunterCapeScript, reconcile any destination or daily-limit rule upstream lacks against the wiki. Done when the feature's build boots (track.sh up) and the hunter cape's Teleport op runs upstream's script.
