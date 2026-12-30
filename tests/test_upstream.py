"""What upstream's AGENTS.md refuses is refused by land.py --check of a change with a feature, by file and line: harness/upstream.py."""
import json
import re
import subprocess
import unittest
from pathlib import Path
from unittest import mock

from tests.sandbox import Sandbox, sh
import ids
import upstream

TOOL = Path.home() / "src/OpenRune-Server" / ids.SCRIPT
SOURCE, GAMEVALS = "content/a/src/main/kotlin/a/Traps.kt", "content/a/src/main/resources/gamevals.toml"
TEST, DATA = "content/a/src/test/kotlin/a/ATest.kt", ".data/raw-cache/map/area/a.toml"
NAMES = '''package a
val old = "obj.old_$n"
'''
TRAPS = '''package a
@Singleton
class Traps @Inject constructor(private val npcs: Repo) : PluginScript() {
    private val traps = HashMap<Int, Trap>()   // Player by Trap.owner
    private val leaked = HashSet<Player>()
    private var last: Player? = null
    private val byUid = HashMap<PlayerUid, MutableSet<Npc>>()
    private val uidToPlayer = HashMap<PlayerUid, Player>()
    private val weak: MutableMap<Player, Int> =
        Collections.synchronizedMap(WeakHashMap())
    private val pending = HashSet<Player>()
    private val sessions = HashSet<Player>()
    private val nodes = ArrayList<Npc>()
    private val handler: (Player) -> Unit = {}
    private val approaches = HashMap<Int, Approach>()

    fun enter(player: Player) {
        pending += player
        try { go(player) } finally {
            pending.remove(player)
        }
    }

    fun begin(player: Player) {
        sessions += player
        worldQueues.add(5) { finish(player) }
    }

    private fun finish(player: Player) {
        sessions.remove(player)
    }

    private fun tick() {
        nodes.removeIf { !it.isSlotAssigned }
        for (a in approaches.values) if (a.npc?.isSlotAssigned == false) a.npc = null
    }

    fun logout(player: Player) {
        leaked.remove(player)
        val struck = HashSet<Player>()
    }
}

class Trap(val owner: Player)

class Approach(var npc: Npc?)
'''
FORMS = '''package a
val ROW by lazy { row() }
val BLESSINGS = mapOf<String, Int>("obj.a" to 8, "obj.b" to 6)
fun nest(weights: Map<String, Int>, roll: Int): String {
    var bound = 0
    return weights.entries.first { (_, weight) ->
        bound += weight
        roll < bound
    }.key.also { invAdd(it) }
}
fun give(): Row? {
    var left = random.of(100)
    for (row in rows()) {
        left -= row.weight
        if (left < 0) return row
    }
    return null
}
'''
ALLOWED = '''package a
val ROW = row() // by lazy
val LINES = mapOf("npc.a" to Line("x") { happy }, "npc.b" to Line("y") { sad })
val STAGES = mapOf(1 to "a", 2 to "b")
val TILES = setOf(CoordGrid(1, 2, 0), CoordGrid(1, 3, 0))
enum class Phase(val row: String) { ONE("dbrow.a"), TWO("dbrow.b") }
fun give(points: Map<Player, Double>) {
    if (random.of(100) < 5) invAdd("obj.a")
    var total = 0
    for (n in counts()) total += n
    var share = 0.0
    points.entries.first { share += it.value; random.randomDouble() < share }
}
'''
REWARD = """package a
import a.invAdd
class A : PluginScript() {
    override fun ScriptContext.startup() {
        onPlayerLogin { greet() }
        onOpHeld1("obj.a") {
            invDel(inv, "obj.a")
        }
        onOpHeld1("obj.c") {
            invDel(inv, "obj.c")
            chatNpc(happy, "x")
            mes("y")
        }
        onOpHeld1("obj.b") {
            mesbox("x")
            open()
        }
    }

    private fun ProtectedAccess.invAddOwn() {
        locRepo.add(door, 5) // invAdd(inv, "obj.a")
    }
%s}
"""
FORM = {   # rule: a refused form of it, and the allowed ones beside it
    "enum-number": ('import dev.openrune.types.enums.enum as cacheEnum\nval A = cacheEnum<Int, String>(1234)\n', ['import dev.openrune.types.enums.enum\nval A = enum<Int, String>("pets")\n', "val A = enum<Int, Int>(1234)\n"]),
    "shop-rates": ('fun a() {\n    shops.open(player, "A, b", "inv.a", 60.0, SELL, 2.0)\n    shops.open(player, npc, "A", "inv.a")\n}\n',
                   ['fun a() {\n    shops.open(player, "A", "inv.a", buyPercentage = 60.0, sellPercentage = if (done) 90.0 else 100.0)\n}\n', "const val JAR_PRICE = 2000\nfun a() {\n    invTakeFee(JAR_PRICE)\n}\n"]),
    "every-type": ("val A = ServerCacheManager.getNpcs().values.filter { it.big }\n", ["fun a(id: Int) = ServerCacheManager.getObjects().containsKey(id) || ServerCacheManager.getNpcs()[id] != null\n"]),
    "silent-lookup": ("override fun ScriptContext.startup() {\n    val spell = spells.find(SPELL) ?: return\n}\n", ['override fun ScriptContext.startup() {\n    val spell = checkNotNull(spells.find(SPELL)) { "x" }\n    onOpHeld1(KIT) { find() ?: return@onOpHeld1 }\n}\nfun a() {\n    find() ?: return\n}\n']),
    "constant-case": ("object A {\n    private val safeTiles = setOf(1)\n}\n", ["class A(val b: Int = 1) {\n    val c = 5\n    fun d() {\n        val e = 1\n    }\n}\nval f = HashMap<Int, Int>()\nval g = make(1)\nval m = \"a $f\"\nval n = \"a\" + g\nval Player.h by intVarBit(H)\nobject I : J() {\n    override val k = 1\n    val l get() = 1\n}\n"]),
    "diary": ('fun a() {\n    player.set("varbit.ardougne_diary_easy_complete", 1)\n}\n', ['val Player.done by boolVarBit("varbit.ardougne_diary_easy_complete")\nval B = "obj.witches_diary"\n'])}
READ = {"tool": "get_inventory", "arguments": {"inventoryId": 93}, "expect": {"items": [{"itemId": 1}]}}
ACT, GONE, OUT = {"tool": "item_action", "arguments": {"itemId": 1, "option": "Open"}}, {"tool": "type_chat", "arguments": {"text": "::tele 3 3 0"}}, {"tool": "relog"}
FULL, TOLD = {**READ, "expect": {"itemCount": 28}}, {"tool": "get_dialogue", "expect": {"text": "You have no room."}}
TRACKER = {"tool": "get_script_history", "arguments": {"scriptId": 7197}, "expect": {"events": [{"args": "[7197, 1"}]}}
BATCH = {"tool": "run_batch", "arguments": {"steps": [{k: v for k, v in TRACKER.items() if k != "expect"}]}, "expect": {"steps": [{"tool": "get_script_history"}]}}
CASES = {   # case: code that asks it; scenarios that do not show it; scenarios that do
    "full": (["fun a() {\n    invAddOrDrop(objRepo, x)\n}\n", "fun a() {\n    player.invTransaction(inv) {\n        val target = select(inv)\n        insert {\n            obj = 1\n        }\n    }\n}\n"], [[ACT, READ], [FULL, ACT], [ACT, FULL]], [[FULL, ACT, READ]]),
    "sale": (["fun a() {\n    invDel(inv, COINS, 5)\n    invAdd(inv, x)\n}\n", 'fun a() {\n    player.invTransaction(inv) {\n        val target = select(inv)\n        delete(target, "obj.coins".asRSCM(RSCMType.OBJ), 5)\n        add(target, x, 1)\n    }\n}\n'], [[FULL, ACT, READ], [ACT, TOLD]], [[FULL, ACT, TOLD]]),
    "logout": (["fun a(player: Player) {\n    npcRepo.add(npc, 5)\n}\n", "fun a() {\n    if (invDel(inv, x).failure) return\n    delay(2)\n    place(trap)\n}\n",
                "fun ProtectedAccess.a() {\n    locRepo.add(\n        trap,\n        Int.MAX_VALUE,\n    )\n}\n"], [[OUT, ACT, READ], [ACT, OUT]], [[ACT, OUT, READ]]),
    "teleport": (["fun a() {\n    val r = 1\n}\n\noverride fun ScriptContext.startup() {\n        onOpLoc1(DOOR) {\n            regionRepo.add(template)\n        }\n}\n", "fun a(access: ProtectedAccess) {\n    val r = regionRepo.add(template)\n}\n"], [[GONE, ACT, READ]], [[ACT, GONE, READ]]),
    "loot": (["fun a() {\n    lootTracker.track(player, x)\n}\n", "fun a() {\n    val x = table.roll(player, ArgMap()).toDropList()\n}\n"], [[ACT, READ]], [[ACT, TRACKER], [ACT, BATCH]])}
JAVA = {   # what the compiler makes of it: there is no Kotlin compiler here
    "jakarta/inject/Inject": "import java.lang.annotation.*; @Retention(RetentionPolicy.RUNTIME) public @interface Inject {}",
    "org/rsmod/game/entity/Player": "public class Player {}", "org/rsmod/game/entity/Npc": "public class Npc {}", "org/rsmod/game/entity/PlayerUid": "public class PlayerUid {}",
    "a/Repo": "import org.rsmod.game.entity.*; import java.util.*; public class Repo { @jakarta.inject.Inject Repo() {} List<Player> players; }",
    "a/Traps": """import org.rsmod.game.entity.*; import java.util.*;
public class Traps { @jakarta.inject.Inject Traps() {} private Repo npcs; private HashMap<Integer, Trap> traps; private HashSet<Player> leaked; private Player last;
  private HashMap<PlayerUid, Set<Npc>> byUid; private HashMap<PlayerUid, Player> uidToPlayer; private Map<Player, Integer> weak; private HashSet<Player> pending; private HashSet<Player> sessions; private ArrayList<Npc> nodes;
  private java.util.function.Consumer<Player> handler; private HashMap<Integer, Approach> approaches; private HashSet<Player> livesOwn; }
class Trap { private Player owner; } class Approach { private Npc npc; }"""}


class Text(unittest.TestCase):
    def test_strings_and_comments_are_told_from_code(self):
        code, strings = upstream.split('a("x ${b["k"]} \\" y") // "c"\n/* " /* */ */ d("""r"""", \'"\') `e"f`')
        self.assertEqual([s for _, _, s in strings], ["k", 'x ${b["k"]} \\" y', 'r"'])
        self.assertEqual(re.sub(r" +", " ", code), 'a( b[ ] ) \n d( , ) `e"f`')

    def test_what_is_no_loot_no_table_and_no_deferral_is_let_through(self):
        shapes = lambda text, path=SOURCE: [rule for _, rule, _ in upstream.shapes(path, *upstream.split(text))]
        self.assertEqual(shapes(ALLOWED), [])
        self.assertEqual(shapes(FORMS), ["upstream/lazy", "upstream/own-roll", "upstream/own-roll", "upstream/data-in-kotlin"])
        self.assertEqual(shapes(FORMS.replace("invAdd(it)", "attack(it)")), ["upstream/lazy", "upstream/data-in-kotlin"])   # an attack is picked, not an item
        self.assertEqual(shapes('val P = mapOf("obj.a" to 1, "obj.b" to 2)', "content/a/pack/src/main/kotlin/a/Pack.kt"), [])


    def test_a_refused_and_an_allowed_form_of_each_rule_told_from_a_source(self):
        shapes = lambda text, path=SOURCE: [rule.split("/")[1] for _, rule, _ in upstream.shapes(path, *upstream.split(text))]
        for rule, (refused, allowed) in FORM.items():
            self.assertEqual([rule], shapes(refused), refused)
            for text in allowed:
                self.assertEqual([], shapes(text), text)
        for refused in ("getItem(SPELL_OBJ)?.let(spells::getObjSpell) ?: return", 'getNpc("npc.a")\n        ?.let { b(it) }\n        ?.size ?: return null', "getItem(\n        A.KIT.asRSCM(RSCMType.OBJ),\n    ) ?: return@b"):
            self.assertEqual(["silent-lookup"], shapes(f"fun a() {{\n    val c = ServerCacheManager.{refused}\n}}\n"), refused)
        self.assertEqual(["silent-lookup"], shapes("override fun ScriptContext.startup() {\n    val c = ServerCacheManager.getItem(KIT) ?: return\n}\n"))   # once
        for allowed in ("ServerCacheManager.getItem(message.id) ?: return", 'ServerCacheManager.getItem("obj.a_$b") ?: return', 'checkNotNull(ServerCacheManager.getItem(SPELL_OBJ)) { "No item for spell: $SPELL_OBJ" }\n    val d = b() ?: return',
                        'checkNotNull(spells.getObjSpell(spellObj)) { "No spell for item: $SPELL_OBJ" }', "ServerCacheManager.getItem(KIT)?.size ?: 0"):
            self.assertEqual([], shapes(f"fun a() {{\n    val c = {allowed}\n}}\n"), allowed)
        self.assertEqual(["constant-case"], shapes("class A {\n    companion object {\n        const val maxHits = 3\n        const val MAX = 3\n    }\n}\n"))
        self.assertEqual(["diary"], shapes('var Player.done by intVarBit("varbit.ardougne_diary_easy_complete")\nfun a(player: Player) {\n    player.done = 1\n}\n'))
        self.assertEqual([], shapes(FORM["diary"][0], "content/diaries/src/main/kotlin/a/A.kt"))   # the diaries' own module


class Cases(unittest.TestCase):
    def test_what_a_changes_code_asks_of_its_scenarios(self):
        def asked(more):
            text = REWARD % more
            with mock.patch.multiple(upstream, kotlin=lambda *_: {SOURCE: set(range(1, text.count("\n") + 1))}, show=lambda *_: text):
                return upstream.asked(None, "c", "s")
        self.assertEqual({}, asked("fun near(player: Player) = 1\n\nfun respawn() {\n    npcRepo.add(Npc(SPOT, free), Int.MAX_VALUE)\n}\n"))   # the world's own
        self.assertEqual({}, asked("fun a() {\n    invDel(inv, COINS, 5)\n    invAdd(player.worn, GLOVE)\n}\n"))   # worn: no inventory is too full for it
        self.assertEqual({}, asked(""))   # an import, a comment, a definition, a take a talk follows, one handler's take beside another's wait, a door for a while
        for case, (codes, _, _) in CASES.items():
            for code in codes:
                self.assertIn(case, asked(code), code)
        self.assertEqual({"quest": (f"{SOURCE}:24", "asks for a quest")}, asked('fun a() {\n    if (!QuestRequirements.hasCompleted(player, "x")) return\n}\n'))
        text = REWARD % CASES["full"][0][0]
        with mock.patch.multiple(upstream, kotlin=lambda *_: {SOURCE: {1}}, show=lambda *_: text):
            self.assertEqual({}, upstream.asked(None, "c", "s"))   # another's line

    def test_what_a_scenario_shows(self):
        shown = lambda *steps, **more: upstream.shown([{"id": "a", "steps": list(steps), **more}])
        for case, (_, not_yet, does) in CASES.items():
            for steps in not_yet:
                self.assertNotIn(case, shown(*steps), steps)
            for steps in does:
                self.assertIn(case, shown(*steps), steps)
        self.assertNotIn("loot", shown(ACT, TRACKER, on=["mobile_admin"]))   # a phone leaves no recording
        self.assertEqual({"full", "logout", "teleport", "loot"}, shown(FULL, ACT, GONE, OUT, READ, TRACKER))   # one scenario, all of it
        modes = [{"id": q, "quests": q, "steps": [READ]} for q in upstream.MODES]
        self.assertEqual({"quest"}, upstream.shown(modes))
        self.assertEqual(set(), upstream.shown([modes[1], {"id": "b", "steps": [READ]}]))   # not said to be of the other mode


@unittest.skipUnless(TOOL.is_file(), "upstream's tool is in the server's clone")
class Upstream(Sandbox):
    def setUp(self):
        super().setUp()
        java, classes = self.d / "java", self.d / "classes"
        for name, text in JAVA.items():
            (java / name).parent.mkdir(parents=True, exist_ok=True)
            (java / f"{name}.java").write_text(f"package {name.rsplit('/', 1)[0].replace('/', '.')}; {text}")
        subprocess.run(["javac", "-d", classes, *java.rglob("*.java")], check=True)
        for f in classes.rglob("*.class"):
            f.write_bytes(f.read_bytes().replace(b"\0\x0aTraps.java", b"\0\x08Traps.kt"))
        (self.d / "bin").mkdir()   # GitHub, with the open PRs of prs.json and none of ours
        (self.d / "bin/gh").write_text('#!/bin/sh\nprintf "HTTP/2.0 200 X\\r\\n\\r\\n"\ncase "$*" in *state=open*) cat "$SANDBOX/prs.json";; *) echo "[]";; esac\n')
        (self.d / "bin/gh").chmod(0o755)
        (self.d / "prs.json").write_text("[]")
        self.env["PATH"] = f"{self.d}/bin:{self.env['PATH']}"
        self.write_config(gamevals=True, check='echo "$HD_TREE" >> "$SANDBOX/checked"; mkdir -p content/a/build/classes/kotlin; cp -r "$SANDBOX/classes" content/a/build/classes/kotlin/main')
        self.put(self.server, {ids.SCRIPT: TOOL.read_text(), ids.MANIFEST: "[max_ids]\nobj = 100\n", SOURCE: NAMES, GAMEVALS: "[gamevals.obj]\nold = -1\n", ".gitignore": ".worktrees/\nbuild/\n"})
        self.git("server", "push", "-q", "origin", "main")
        self.git("server", "push", "-q", "fork", "main:staging")
        self.git("server", "fetch", "-q", "--all")

    def put(self, w, files):
        for name, text in files.items():
            (w / name).parent.mkdir(parents=True, exist_ok=True)
            (w / name).write_text(text)
        sh(w, "git", "add", ".", env=self.env)
        sh(w, "git", "commit", "-qm", "feat: x", env=self.env)

    def branch(self, slug, files, feature=True):
        self.change(slug, criteria=[{"id": "scope", "text": "all", "source": "x", "paths": ["*"]}])
        if feature:   # the user's word
            p = self.d / "changes" / slug / "change.md"
            p.write_text(p.read_text().replace("---\n", f"---\nfeature: feat/{slug}\n", 1))
        self.git("server", "worktree", "add", "-q", "-b", f"dev/{slug}", f".worktrees/{slug}", "refs/remotes/origin/main")
        self.put(self.server / ".worktrees" / slug, files)

    def refused(self, slug):
        out = self.land(slug, "--check", ok=1)
        return sorted(tuple(re.match(r"FAIL (\S+) \S+?([^/]+:\d+) (.*?)(?: -> .*)?$", x).groups()) for x in dict.fromkeys(out.splitlines()) if x.startswith("FAIL"))

    def test_the_lines_of_what_a_change_builds_on_are_not_its_own(self):
        self.branch("first", {SOURCE: NAMES + 'val a = "loc.trap_${kind.key}_full"\n'}, feature=False)
        self.hd("ready", "first")
        self.land("first")
        self.branch("second", {"content/a/note.txt": "1\n"})
        w = self.server / ".worktrees/second"
        sh(w, "git", "merge", "-q", "--no-edit", "dev/first", env=self.env)
        self.land("second", "--check")
        self.put(w, {SOURCE: NAMES + 'val a = "loc.trap_${kind.key}_full"\nval b = "loc.trap_" + kind\n'})
        self.assertEqual(self.refused("second"), [("upstream/gameval-built", "Traps.kt:4", '"loc.trap_" is a base plus a suffix')])

    def test_a_name_put_together_and_a_reverse_mapping_are_refused_on_its_own_lines(self):
        self.branch("names", {SOURCE: NAMES + '''import dev.openrune.rscm.RSCM.getReverseMapping
val a = "loc.trap_${kind.key}_full"
val b = "loc.trap_" + kind
val C = listOf("npc.a", "npc.b").filter { it.startsWith("npc.a_") }
val d = "varbit.rank_%03d".format(n)
val e = "$table.x".asRSCM(RSCMType.OBJ)
val f = RSCM.getReverseMapping(RSCMType.LOC, id)
val G = setOf("obj.whole", "obj.other") + more // "obj.x_$n"
val h = "A message of $n" + "obj.whole".takeIf { it.startsWith("obj.") }
'''})
        self.assertEqual(self.refused("names"), [
            ("upstream/gameval-built", "Traps.kt:4", '"loc.trap_${kind.key}_full" is a template'),
            ("upstream/gameval-built", "Traps.kt:5", '"loc.trap_" is a base plus a suffix'),
            ("upstream/gameval-built", "Traps.kt:6", '"npc.a_" is a startsWith prefix'),
            ("upstream/gameval-built", "Traps.kt:7", '"varbit.rank_%03d" is a template'),
            ("upstream/gameval-built", "Traps.kt:8", '"$table.x" is a template'),
            ("upstream/reverse-mapping", "Traps.kt:9", "calls RSCM.getReverseMapping")])
        self.assertFalse((self.d / "checked").exists(), "refused before anything is built")

    def test_what_upstreams_reviews_keep_finding_is_refused_and_the_allowed_form_is_not(self):
        quirks = "docs/quirks.md"
        self.put(self.server, {quirks: "# Quirks\nold\n"})
        self.git("server", "push", "-q", "origin", "main")
        self.git("server", "fetch", "-q", "origin")
        self.branch("forms", {quirks: "# Quirks\nold\nnew\n", SOURCE: FORMS})
        self.assertEqual([(rule, at) for rule, at, _ in self.refused("forms")], [
            ("upstream/data-in-kotlin", "Traps.kt:3"), ("upstream/lazy", "Traps.kt:2"), ("upstream/own-roll", "Traps.kt:12"),
            ("upstream/own-roll", "Traps.kt:5"), ("upstream/quirk", "quirks.md:3")])
        self.assertFalse((self.d / "checked").exists(), "refused before anything is built")
        self.put(self.server / ".worktrees/forms", {quirks: "# Quirks\n", SOURCE: NAMES, TEST: FORMS.replace("by lazy {", "= run {") + 'val a = "loc.trap_" + kind // by lazy\n'})
        self.land("forms", "--check")   # of a test, by lazy alone is refused

    def test_a_lazy_test_and_a_mark_in_the_raw_cache_are_refused_where_added_and_not_where_removed(self):
        self.put(self.server, {TEST: "package a\nval old by lazy { 1 }\n", DATA: "# UNVERIFIED: old (none)\nx = 1\n"})
        self.git("server", "push", "-q", "origin", "main")
        self.git("server", "push", "-q", "fork", "main:staging")
        self.git("server", "fetch", "-q", "--all")
        self.branch("added", {TEST: "package a\nval old by lazy { 1 }\nval t by lazy { 1 }\n", DATA: '# UNVERIFIED: old (none)\nx = 1\ny = -1 # UNVERIFIED: the outline (none)\nz = "#ff981f"\n# a note\n'})
        self.assertEqual([(rule, at) for rule, at, _ in self.refused("added")], [("upstream/comment-in-data", "a.toml:3"), ("upstream/comment-in-data", "a.toml:5"), ("upstream/lazy", "ATest.kt:3")])
        self.assertFalse((self.d / "checked").exists(), "refused before anything is built")
        self.branch("removed", {TEST: "package a\nval old = 1\n", DATA: "x = 1\n"})
        self.land("removed", "--check")

    def test_a_pack_nothing_reads_a_document_in_a_module_and_a_params_number_are_refused_and_their_allowed_forms_are_not(self):
        pack, npcs = "content/a/pack/src/main/kotlin/a/APluginPack.kt", "content/a/pack/src/main/resources/pack/configs/a_npcs.toml"
        params = '[[npc]]\nid = "npc.a"\n[npc.params]\n"param.attackrate" = 4\n"param.death_sound" = %s\n[[item]]\n[item.params]\n"param.death_sound" = 512\n'
        self.put(self.server, {"api/Params.kt": 'val attackrate: ParamInt = param("attackrate")\nval death_sound: ParamSynth = param("death_sound")\n', "content/a/OLD.md": "old\n"})
        self.git("server", "push", "-q", "origin", "main")
        self.git("server", "push", "-q", "fork", "main:staging")
        self.git("server", "fetch", "-q", "--all")
        self.branch("added", {"content/a/pack/build.gradle.kts": "plugins {}\n", npcs: params % 512, "content/a/README.md": "x\n"})
        out = self.land("added", "--check", ok=1)
        for said in ("upstream/pack-unread content/a/pack has no PluginPack", "upstream/doc-in-module content/a/README.md", f"upstream/param-number {npcs}:5 gives param.death_sound, a Synth, the number 512"):
            self.assertIn(said, out)
        self.assertEqual(3, len({x for x in out.splitlines() if x.startswith("FAIL")}))
        self.branch("allowed", {"content/a/pack/build.gradle.kts": "plugins {}\n", npcs: params % '"synth.a"', pack: "package a\nclass APluginPack : PluginPack()\n", "content/a/OLD.md": "new\n", "docs/a.md": "x\n"})
        self.assertIn("left no class of", self.land("allowed", "--check", ok=75))   # past what its text shows: the sandbox compiles no such file

    def test_a_change_that_gives_an_item_is_marked_once_a_full_inventory_is_shown_or_said_not_to_apply(self):
        for slug, row in {"shown": {"id": "full", "text": "held and dropped", "source": "wiki", "on": ["admin"], "steps": [FULL, ACT, READ]},
                          "spared": {"id": "no-full", "text": "the act frees the slot it fills", "source": "wiki", "without": "full"}}.items():
            self.branch(slug, {SOURCE: NAMES + "fun a() {\n    invAdd(inv, x)\n}\n"}, feature=False)
            said = self.hd("ready", slug, ok=1)
            self.assertIn(f"full: {SOURCE}:4 gives an item -> get_inventory expecting itemCount 28", said)
            self.assertNotIn("logout", said)
            (self.d / "p.json").write_text(json.dumps([row]))
            self.hd("ask", slug, "a case its code asks", "--option", "add:it:correct", "--recommend", "add", "--propose", self.d / "p.json")
            self.hd("answer", slug, "add")
            self.assertIn(f"{slug}: ready", self.hd("ready", slug))
            self.assertIn("land", self.next(slug))   # and nothing to judge
        self.assertIn("no scenario of full", self.hd("show", "spared"))
        self.change("odd", criteria=False)
        for row in ({"without": "luck"}, {"quests": "none", "steps": [READ]}, {"without": "full", "steps": [READ]}):
            (self.d / "changes/odd/criteria.json").write_text(json.dumps([{"id": "a", "text": "a", "source": "a", **row}]))
            self.hd("criteria", "odd", ok=1)

    def test_what_landed_before_a_rule_is_refused_of_its_package(self):
        self.branch("first", {SOURCE: FORMS}, feature=False)   # nothing of upstream's is asked of it
        self.agree("first", [{"id": "scope", "text": "all", "source": "x", "paths": ["*"]}, {"id": "no-full", "text": "none is shown here", "source": "x", "without": "full"}])
        self.hd("ready", "first")
        self.land("first")
        p = self.d / "changes/first/change.md"
        p.write_text(p.read_text().replace("---\n", "---\nfeature: feat/first\n", 1))
        self.git("server", "branch", "feat/first", "dev/first")
        self.hd("ready", "pr-feat-first-server")
        self.assertIn("FAIL upstream/lazy", self.land("pr-feat-first-server", "--check", ok=1))
        self.assertIn("upstream/lazy", self.hd("show", "pr-feat-first-server"))   # its failed verdict

    def test_a_package_that_lists_guesses_marks_them_in_its_code(self):
        self.package()
        body, w = self.d / "changes/pr-feat-first-server/pr-body.md", self.server / ".worktrees/pr-feat-first-server"
        body.parent.mkdir(exist_ok=True)
        body.write_text("## Summary\nx\n\n**Guesses, where I found no source:**\n- the rate\n")
        self.put(w, {DATA: "x = 1\n", "content/a/pack/src/main/resources/pack/configs/a_npcs.toml": "y = 1\n"})
        self.hd("ready", "pr-feat-first-server")   # names and data alone: the list is the guess's place
        self.put(w, {SOURCE: NAMES + "val rate = 5\n"})
        self.assertIn("lists guesses and no line of its own marks one", self.hd("ready", "pr-feat-first-server", ok=1))
        body.write_text("## Summary\nx\n\n**Guesses:** none.\n")
        self.hd("ready", "pr-feat-first-server")
        body.write_text("## Summary\nx\n\n**Guesses, where I found no source:**\n- the rate\n")
        self.put(w, {SOURCE: NAMES + "val rate = 5 // UNVERIFIED: the rate (no recording)\n"})
        self.hd("ready", "pr-feat-first-server")

    def test_a_name_still_unnumbered_is_refused_once_live_has_numbered_it(self):
        self.branch("first", {GAMEVALS: "[gamevals.obj]\nold = -1\nmine = -1\n"})
        self.land("first", "--check")   # live has no such name yet: the merge numbers it
        self.hd("ready", "first")
        self.land("first")
        number = re.search(r"mine = (\d+)", self.at_live(GAMEVALS))[1]
        self.branch("second", {GAMEVALS: "[gamevals.obj]\nold = -1\nmine = -1\nnew = -1\n"})
        self.assertEqual(self.refused("second"), [("upstream/unnumbered", "gamevals.toml:3", "obj.mine is still -1 and live has numbered it")])
        self.put(self.server / ".worktrees/second", {GAMEVALS: f"[gamevals.obj]\nold = -1\nmine = {number}\nnew = -1\n"})
        self.land("second", "--check")

    def package(self):
        """A landed member, and its package's branch as a dev picks it: the new name still -1. Returns live's number."""
        self.branch("first", {GAMEVALS: "[gamevals.obj]\nold = -1\nmine = -1\n"})
        self.land("first", "--check")
        self.hd("ready", "first")
        self.land("first")
        self.git("server", "worktree", "add", "-q", "-b", "feat/first", ".worktrees/pr-feat-first-server", "dev/first")
        return re.search(r"mine = (\d+)", self.at_live(GAMEVALS))[1]

    def test_a_packages_new_names_are_numbered_when_it_is_marked(self):
        number, w = self.package(), self.server / ".worktrees/pr-feat-first-server"
        (w / GAMEVALS).write_text("[gamevals.obj]\nold = -1\nmine = 7\n")
        self.assertIn("holds what is not committed", self.hd("ready", "pr-feat-first-server", ok=1))
        self.git("server", "-C", w, "checkout", "-q", ".")
        out = self.hd("ready", "pr-feat-first-server")
        self.assertIn(f"obj.mine: -1 -> {number}   (new)", out)   # the number the landing gave it: the name's own
        head = self.git("server", "rev-parse", "feat/first")
        self.assertIn(f"ready {head}", out)
        self.assertEqual(self.git("server", "show", f"{head}:{GAMEVALS}"), f"[gamevals.obj]\nold = -1\nmine = {number}")   # old is upstream's to number
        self.assertEqual(self.git("server", "rev-list", "--count", "dev/first..feat/first"), "1")
        self.assertIn(f"ready {head}", self.hd("ready", "pr-feat-first-server"))   # nothing left to write
        self.put(w, {GAMEVALS: "[gamevals.obj]\nold = -1\nmine = 60000\n"})
        self.git("server", "worktree", "remove", w)
        self.assertNotIn("->", self.hd("ready", "pr-feat-first-server"))   # free, though not live's
        self.assertFalse(w.exists() and self.git("server", "-C", w, "status", "--porcelain"))

    def test_a_marked_package_whose_number_main_took_is_a_run_and_moves_without_live(self):
        number, live = self.package(), self.live()
        self.hd("ready", "pr-feat-first-server")
        self.assertNotIn("other names", self.next("pr-feat-first-server"))
        self.put(self.server, {GAMEVALS: f"[gamevals.obj]\nold = -1\ntheirs = {number}\n"})
        self.git("server", "push", "-q", "origin", "main")
        self.git("server", "fetch", "-q", "origin")
        line = self.next("pr-feat-first-server")
        self.assertIn('Agent(dev, "hd show pr-feat-first-server code")', line)
        self.assertIn(f"upstream main now gives its numbers to other names: obj.mine {number} (theirs)", line)
        self.assertRegex(self.hd("ready", "pr-feat-first-server"), rf"obj.mine: {number} -> (?!{number}\b)\d+   \(upstream main gives it to theirs\)")
        self.assertNotIn("other names", self.next("pr-feat-first-server"))
        self.assertEqual(self.live(), live)   # nothing landed for it

    def test_an_open_prs_numbers_are_fetched_from_upstream(self):
        number = self.package()
        self.git("server", "checkout", "-q", "-b", "theirs")
        self.put(self.server, {GAMEVALS: f"[gamevals.obj]\nold = -1\ntheirs = {number}\n"})
        sha = self.git("server", "rev-parse", "HEAD")
        self.git("server", "push", "-q", "origin", "HEAD:refs/pull/5/head")
        self.git("server", "checkout", "-q", "main")
        self.git("server", "branch", "-qD", "theirs")
        self.git("server", "reflog", "expire", "--expire=now", "--all")
        self.git("server", "gc", "-q", "--prune=now")
        (self.d / "prs.json").write_text(json.dumps([{"number": 5, "head": {"sha": sha, "ref": "theirs"}, "user": {"login": "someone"}}]))
        self.assertIn("obj.mine: -1 -> ", self.hd("ready", "pr-feat-first-server"))
        self.assertNotIn(f"mine = {number}", self.git("server", "show", f"feat/first:{GAMEVALS}"))

    def test_a_held_player_is_refused_but_in_an_allowed_form(self):
        self.branch("held", {SOURCE: TRAPS})
        self.assertEqual(self.refused("held"), [
            ("upstream/held-entity", "Traps.kt:4", "Traps.traps outlives a call and holds Player by Trap.owner"),
            ("upstream/held-entity", "Traps.kt:5", "Traps.leaked outlives a call and holds Player"),
            ("upstream/held-entity", "Traps.kt:6", "Traps.last outlives a call and holds Player"),
            ("upstream/held-entity", "Traps.kt:8", "Traps.uidToPlayer outlives a call and holds Player")])

    def test_classes_that_are_not_there_say_nothing_about_the_change(self):
        self.branch("gone", {SOURCE: TRAPS, "content/b/src/main/kotlin/b/Other.kt": "package b\nclass Other\n"})
        self.assertIn("left no class of content/b/", self.land("gone", "--check", ok=75))

    def test_a_file_live_removed_since_is_not_read_and_the_others_are(self):
        other = "content/b/src/main/kotlin/b/Other.kt"
        self.branch("first", {other: "package b\nclass Other\n"}, feature=False)
        self.hd("ready", "first")
        self.land("first")
        self.branch("second", {SOURCE: TRAPS})
        sh(self.server / ".worktrees/second", "git", "merge", "-q", "--no-edit", "dev/first", env=self.env)
        self.assertIn("left no class of content/b/", self.land("second", "--check", ok=75))   # the merge has it
        self.git("server", "checkout", "-q", "--detach", "fork/staging")
        self.git("server", "rm", "-q", other)
        self.git("server", "commit", "-q", "-m", "gone")
        self.git("server", "push", "-q", "fork", "HEAD:staging")
        self.git("server", "checkout", "-q", "main")
        self.assertEqual([at for _, at, _ in self.refused("second")], ["Traps.kt:4", "Traps.kt:5", "Traps.kt:6", "Traps.kt:8"])

    def test_a_pass_the_classes_were_not_read_on_is_checked_again_once(self):
        """The worktree is made afresh: a cached check leaves no classes in it."""
        self.branch("same", {SOURCE: TRAPS}, feature=False)
        self.land("same", "--check")   # fork-only: nothing of this is asked of it
        p = self.d / "changes/same/change.md"
        p.write_text(p.read_text().replace("---\n", "---\nfeature: feat/same\n", 1))
        self.assertEqual(len(self.refused("same")), 4)
        self.assertEqual(len((self.d / "checked").read_text().split()), 2)
        fine = "\n".join(x for x in TRAPS.splitlines() if not re.search(r"va[lr] (traps|leaked|last|uidToPlayer)\b", x))
        self.put(self.server / ".worktrees/same", {SOURCE: fine})
        self.land("same", "--check")
        self.land("same", "--check")
        self.assertEqual(len((self.d / "checked").read_text().split()), 3)


if __name__ == "__main__":
    unittest.main()
