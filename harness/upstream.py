"""What upstream's AGENTS.md and its reviews refuse that a program can see, on the lines a change with a feature adds to upstream main
(docs/ARCHITECTURE.md "Land"). text(): read from the commit, before anything is built. held(): who keeps a Player or an Npc, read
from the classes the check compiled. unmarked(): a package whose text lists guesses its code does not mark. asked() and shown(): what every
server change's scenarios must show of it, and what they do ("Runs and sessions"). Of a test only a by lazy is read: upstream's checkGamevals leaves tests out."""
import functools
import glob
import json
import os
import re
import subprocess

import ids
from facts import git
from room import CouldNotRun

TABLES = "|".join(("area", "bas", "category", "clientscript", "component", "content", "controller", "currency", "dbcol", "dbrow", "dbtable", "enum", "font", "headbar", "hitmark",
                   "hunt", "interface", "inv", "jingle", "loc", "mesanim", "midi", "models?", "npc", "obj", "param", "projanim", "queue", "seq", "spotanim", "stalk", "stat",
                   "struct", "synth", "timer", "varbit", "varcon", "varn", "varnpc", "varobj", "varp", "walktrigger"))
TEST, DATA = re.compile(r"/src/(test|integration)\w*/"), ".data/raw-cache/"
ENTITY = re.compile(r"org\.rsmod\.game\.entity\.(Player|Npc|PathingEntity)")
HOLDER = re.compile(r"java\.util\.(?!function\.|Comparator)|it\.unimi\.dsi\.fastutil\.|kotlin\.(Pair|Triple)$")   # what keeps what its type arguments name


ITEMS = re.compile(r"\b(invAdd\w*|objRepo|ObjRepository|InvObj)\b")   # a file that hands out items: a weighted pick of an attack or a task is no loot
VALUE = r"(?:[§¶]+|-?\d[\w.]*|true|false|(?:\w+\.)*[A-Z][A-Z0-9_]*)"   # § a gameval's literal, ¶ another string, as shapes() marks them: a constant, no call and no lambda
PAIR = re.compile(rf"\s*{VALUE}\s+to\s+{VALUE}\s*")
FIXED = r"(?:-?\d|[§¶]+(?=[ \t]*$|\.asRSCM\b)|'|true\b|false\b|(?:set|list|map|\w*[aA]rray)Of\b|CoordGrid\()"   # how an initializer of fixed data begins: a text only where it is all of it
RATES = ("buyPercentage", "sellPercentage", "changePercentage")   # the last three numbers Shops.open takes, in its order
NAMED = re.compile(r"\bServerCacheManager\s*\.\s*get\w+\s*\(\s*(?:§+|(?:\w+\.)*[A-Z][A-Z0-9_]*)(?:\.asRSCM\([^()]*\))?,?\s*\)")   # a definition the code itself names: one of a variable may be missing in play
CHAINED = re.compile(r"(?:\s*\??\.\s*\w+(?:<[^<>]*>)?\s*(?:\(\))?\s*(?:\{\})?)*\s*(\?:)\s*return\b")   # what follows it up to its return, without what its brackets hold
COMMENT = re.compile(r'''"""[\s\S]*?"""|\'{3}[\s\S]*?\'{3}|"(?:\\.|[^"\\\n])*"|'[^'\n]*'|(#[^\n]*)''')


MODES = ("respect-progress", "assume-completed")   # the quest modes a scenario's `quests` names: the first is every other's
CASES = {   # what upstream's reviews find most of what a player does, and what a scenario of each holds
    "full": "get_inventory expecting itemCount 28, then the act, then a reading of what was given and what was held (get_inventory, list_ground_items)",
    "sale": "get_inventory expecting itemCount 28 and the price held, then the purchase, then what the player is told of why it is not delivered (get_dialogue, get_chat_history or get_widget)",
    "logout": "the act, then `relog` in the middle of it, then a reading of what the player has and what is left behind",
    "teleport": "the act, then ::tele away in the middle of it, then a reading of what the player has and what is left behind",
    "quest": f"one criterion with `quests: {MODES[0]}` and one with `quests: {MODES[1]}`, each reading what the player is let do",
    "loot": "on a desktop, get_script_history of the loot tracker's script (7191 to 7198) with what it was sent"}
GIVE = r"(?<!fun )(?<!\w\.)\b(?:invAdd\w*)\s*\((?!\s*(?:player\.)?worn\b)"   # what is put on the body meets no full inventory
MOVE = r"\binvTransaction\s*\([^{};]*\{(?:[^{}]|\{[^{}]*\})*?(?<!\w)(?<!\.)(add\s*\(|insert\s*\{)"   # what a transaction of its own puts in
FEE = r"\binvTakeFee\s*\(|\b(?:invDel\w*|delete)\s*\([^;{}]*?\bCOINS\b"
PLACE = r"\b(?:npcRepo|conRepo|regionRepo|instances)\s*\.\s*(?:add|create\w*)\s*\(|\blocRepo\s*\.\s*(?:add|change)\([^;{}]{0,200}?\bInt\.MAX_VALUE\b"   # a loc for a while gives its place back by itself
WAIT = r"\b(?:delay\w*|arriveDelay|loadDelay|chat(?:Npc|Player)\w*|mesbox\w*|(?:double)?objbox\w*|choice\d\w*|menu|countDialog|confirm\w+|startDialogue|player(?:Walk|Run|Move)\w*|(?:weak|strong|long)?[qQ]ueue|worldQueues\s*\.\s*add)\s*[({]"
TAKE = r"\b(?:invDel\w*|invTakeFee|invClear)\s*\("
DONE = rf"{WAIT}|\b(?:mes|anim|resetAnim|spotanim|sound\w*|midi\w*|face\w*|if|when|while|for)\s*\("   # what follows a wait and moves nothing: a talk's lines, a look
QUEST = r"\bQuestRequirements\s*\.\s*(?:has\w+|isOnQuest|satisfies)\s*\(|(?<!fun )\b(?:hasCompletedQuest|isQuestCompleted)\s*\("
LOOT = r"(?<!fun )\blootTracker\w*\s*[.(]|\btoDropList\s*\("


def split(text: str) -> tuple:
    """(code, strings) of Kotlin text: the code with comments and strings blanked at the same offsets, a template's own code left
    in; each string as (start, end, what is between its quotes)."""
    out, strings, stack, i = list(text), [], [], 0   # stack: (quote, start) of a string, or a template's depth of braces
    token = re.compile(r"//[^\n]*|'(?:\\u\w{4}|\\.|[^\\'\n])'|`[^`\n]*`|\"\"\"|[\"{}]|/\*")
    while i < len(text):
        top, start = stack[-1] if stack else None, i
        if isinstance(top, tuple):
            quote, opened = top
            if text.startswith("${", i):
                stack.append(0)
                i += 2
            elif text.startswith(quote, i) and not (quote == '"""' and text.startswith('""""', i)):
                i += len(quote)
                strings.append((opened, i, text[opened + len(quote):i - len(quote)]))
                stack.pop()
            else:
                i += 2 if quote == '"' and text[i] == "\\" else 1
        elif not (m := token.search(text, i)):
            break
        else:
            start, i = m.start(), m.end()
            if m[0] in ('"', '"""'):
                stack.append((m[0], start))
            elif m[0] == "/*":
                depth = 1
                while depth and (c := re.compile(r"/\*|\*/").search(text, i)):
                    depth, i = depth + (1 if c[0] == "/*" else -1), c.end()
            elif m[0] in "{}":
                if stack and m[0] == "}" and not top:
                    stack.pop()
                else:
                    if stack:
                        stack[-1] += 1 if m[0] == "{" else -1
                    continue
            elif m[0][0] == "`":
                continue
        out[start:i] = [c if c == "\n" else " " for c in text[start:i]]
    return "".join(out), strings


def nested(code: str) -> list:
    """What each offset of split()'s code is directly inside: the offset of the bracket that is open there, -1 at the top of the file."""
    out, open_ = [], [-1]
    for at, c in enumerate(code):
        if c in ")]}" and len(open_) > 1:
            open_.pop()
        out.append(open_[-1])
        if c in "([{":
            open_.append(at)
    return out


def arguments(code: str, at: int) -> list:
    """The arguments of the call whose bracket opens before `at`, as split()'s code has them."""
    out, depth = [""], 1
    for c in code[at:]:
        depth += (c in "([{") - (c in ")]}")
        if not depth:
            break
        out = [*out, ""] if c == "," and depth == 1 else [*out[:-1], out[-1] + c]
    return [x.strip() for x in out if x.strip()]


def added(repo, commit: str, since: str = "", tests: bool = False) -> dict:
    """file -> the lines a commit adds to `since`, else to what it started from of upstream main; those of tests only if asked."""
    out, file = {}, ""
    for line in git(repo.path, "diff", "-U0", "--no-color", "--no-ext-diff", "--no-renames", "--diff-filter=d", *([since, commit] if since else [f"{repo.base}...{commit}"])).splitlines():
        if line.startswith("+++ b/"):
            file = line[6:].rstrip("\t")
        elif (m := re.match(r"@@ -\S+ \+(\d+)(?:,(\d+))? @@", line)) and (tests or not TEST.search(file)):
            out.setdefault(file, set()).update(range(int(m[1]), int(m[1]) + int(m[2] or 1)))
    return out


def kotlin(repo, commit: str, since: str = "") -> dict:
    """The Kotlin of added() that a module compiles: file -> its lines."""
    return {p: lines for p, lines in added(repo, commit, since).items() if p.endswith(".kt") and "/src/main/" in p and lines}


def show(repo, commit: str, path: str) -> str:
    return subprocess.run(["git", "-C", repo.path, "cat-file", "blob", f"{commit}:{path}"], capture_output=True, text=True, check=True).stdout


def shapes(path: str, code: str, strings: list):
    """(offset, rule, note) of each form in a source file that upstream's reviews refuse, of a test the by lazy alone: split()'s code and strings."""
    for m in re.finditer(r"\bby\s+lazy\b", code):
        yield m.start(), "upstream/lazy", "by lazy puts a missing row's error off until a player meets it -> resolve it in startup(), or in a plain val; what an object made in play may never need is a function"
    if TEST.search(path):
        return
    if ITEMS.search(code):
        for m in re.finditer(r"\bvar (\w+)(?:: Int)? = (0\b(?![.\d])|[^\n]*(?:\n[^\n]*)?\b(?:random|nextInt|roll)\w*\b)", code):   # a bound that grows, or a roll that shrinks, by each weight
            x, near = m[1], code[m.end():m.end() + 500]
            end = re.search(rf"\b{x} \+= [^\n]+[\s\S]*?(?:\w+ <=? {x}\b|\b{x} >=? \w+)" if m[2] == "0" else rf"\b{x} -= [^\n]+[\s\S]*?\b{x} <=? 0\b", near)
            if end and (m[2] != "0" or re.search(r"random|nextInt|\broll", code[max(0, m.start() - 300):m.end() + end.end()])):
                yield m.start(), "upstream/own-roll", f"{x} is a weighted roll of its own -> a table of the drop table system (upstream's docs/drops.md), rolled there"
    marked = list(code)   # the strings back at their offsets, as what they are
    for start, end, s in strings:
        marked[start:end] = ("§" if re.fullmatch(rf"(?:{TABLES})\.\w+", s) else "¶") * (end - start)
    marked = "".join(marked)
    for m in re.finditer(r"\bmapOf\s*(?:<[^()]*>\s*)?\(", marked) if not re.search(r"[/-]pack/src/", path) else ():
        entries = arguments(marked, m.end())
        if sum(e.startswith("§") for e in entries) > 1 and all(map(PAIR.fullmatch, entries)):
            yield m.start(), "upstream/data-in-kotlin", "a map of gamevals to constants is game data -> the cache's own enum or table where it has one (gameval_search), else an [[enum]] of the module's pack, read by its generated accessor"
    imported = re.search(r"\bimport dev\.openrune\.types\.enums\.(?:\*|enum\b(?: as (\w+))?)", code)
    for m in re.finditer(rf"\b(?:dev\.openrune\.types\.enums\.enum{'|' + (imported[1] or 'enum') if imported else ''})\s*<[^()]*>\s*\(\s*(?:id\s*=\s*)?(\w+)\s*\)", code):
        if m[1].isdecimal() or re.search(rf"\bval {m[1]}\b[^=\n]*= *\d", code):
            yield m.start(), "upstream/enum-number", "names an enum by its number -> its full gameval, with the number in the module's gamevals.toml where the cache has no name for it"
    for m in re.finditer(r"\b[sS]hops?\s*\.\s*open\s*\(", marked):
        given = arguments(marked, m.end())
        rates = [x.partition("=")[2] for x in given if x.partition("=")[0].strip() in RATES] or [x for x in given if re.fullmatch(r"\d+\.\d+", x)]
        if rates and all(re.fullmatch(rf"\s*{VALUE}\s*", x) for x in rates):
            yield m.start(), "upstream/shop-rates", "opens a shop at rates written in Kotlin -> param.shop_sell_percentage, shop_buy_percentage and shop_change_percentage of its npc, in tenths of a percent, and the shops.open that takes the npc and reads them (ShopParams)"
    for m in re.finditer(r"\b(?:getNpcs|getObjects)\(\)(?!\s*(?:\[|\.\s*(?:containsKey|getValue|get)\b))", code):
        yield m.start(), "upstream/every-type", "goes through every npc or loc type to find some -> name them: their symbols in a list, or a content group or category they are registered by"
    inside = nested(code)
    startup = {m.end() - 1 for m in re.finditer(r"\bfun ScriptContext\.startup\(\)\s*\{", code)}
    silent = {m.start() for m in re.finditer(r"\?:\s*return\b(?!@)", code) if inside[m.start()] in startup}
    for m in NAMED.finditer(marked):
        after = [at for at in range(m.end(), len(code)) if inside[at] == inside[m.start()]]
        if end := CHAINED.match("".join(marked[at] for at in after)):
            silent.add(after[end.start(1)])
    for at in sorted(silent):
        yield at, "upstream/silent-lookup", "does nothing, and says nothing, where a definition or an action the code names is missing -> checkNotNull with what is missing"
    templates = {start for start, _, s in strings if re.search(r"(?<!\\)\$[{A-Za-z_]", s)}
    objects = {m.end() - 1 for m in re.finditer(r"\bobject\b[^{}=;]*\{", code)}
    for m in re.finditer(rf"^[ \t]*(?:@\w+\s+)*((?:(?:public|private|internal|const)\s+)*)val\s+(\w+)\s*(?::[^=\n]+)?=\s*({FIXED})?", marked, re.M):
        if (at := m.start(2)) and not re.fullmatch(r"[A-Z][A-Z0-9_]*", m[2]) and ("const" in m[1] or m[3] and m.start(3) not in templates and (inside[at] == -1 or inside[at] in objects)) and not path.endswith("/Constants.kt"):
            yield at, "upstream/constant-case", f"{m[2]} is a constant -> SCREAMING_SNAKE_CASE"
    for start, _, s in strings if "diar" not in path.lower() else ():
        if re.fullmatch(r"var(?:bit|p)\.(?:achievement_diary\w*|started_\w+_diary|\w+_diary_\w+_complete)", s) and (
                not s.endswith("_complete") or re.search(r"\bset\w*\(\s*$", code[:start]) or (name := re.search(r"\bvar\s+[\w.]+\.(\w+)[^\n]*\bby\b[^\n]*$", code[:start])) and re.search(rf"\b{name[1]}\s*=(?!=)", code)):
            yield start, "upstream/diary", f"{s} is the diary's own progress -> leave the task out: the module that has the diaries will hook it"


def unmarked(repo, commit: str, since: str, body: str) -> bool:
    """A PR's text lists guesses, and of its own lines of code none says UNVERIFIED: where one is. Lines of data and of names alone have no place for it."""
    if not re.search(r"^\*\*Guesses[^*\n]*\*\*[:.\s]*+(?!none\b|no\b)\S", body, re.M | re.I):
        return False
    code = {p: lines for p, lines in added(repo, commit, since).items() if lines and p.endswith((".kt", ".toml")) and not p.startswith(DATA) and not p.endswith("npcs.toml") and not ids.is_ids(p)}
    for path, lines in code.items():
        source = show(repo, commit, path).split("\n")
        if any(re.search(r"(?://|#) UNVERIFIED: .*\w", source[n - 1]) for n in lines):
            return False
    return bool(code)


def asked(repo, commit: str, since: str) -> dict:
    """case -> (`file:line`, what the line does) of each of CASES that a change's own lines ask a scenario of."""
    out = {}
    for path, lines in kotlin(repo, commit, since).items():
        code, strings = split(show(repo, commit, path))
        for start, end, x in strings:
            code = code[:start] + "COINS".ljust(end - start) + code[end:] if x == "obj.coins" else code
        number = lambda at: code.count("\n", 0, at) + 1
        code = re.sub(r"(?m)^[ \t]*import .*$", lambda m: " " * len(m[0]), code)

        def own(pattern, what, *cases):
            if m := next((m for m in re.finditer(pattern, code) if number(m.start()) in lines), None):
                for case in cases:
                    out.setdefault(case, (f"{path}:{number(m.start())}", what))
        own(GIVE, "gives an item", "full")
        for m in re.finditer(MOVE, code):
            if number(m.start(1)) in lines:
                out.setdefault("full", (f"{path}:{number(m.start(1))}", "gives an item"))
        own(QUEST, "asks for a quest", "quest")
        own(LOOT, "gives loot", "loot")
        for m in re.finditer(r"(?ms)^( *)(?:[\w@]+ )*fun (?![^\n]*\bstartup\()[^\n]*?\w+\((?:(?!^\1(?:[\w@]+ )*fun ).)*?^\1\}|^( {8})\S[^\n]*\{(?:[^{}\n]*->)?[ \t]*\n.*?^\2\}", code):   # a function, or a handler of startup(): upstream's format closes each at its own indent
            taken = re.search(rf"({TAKE})[\s\S]*?({WAIT})[\s\S]*", m[0])
            taken = taken if taken and re.search(r"\b\w+\s*\(", re.sub(DONE, "", m[0][taken.start(2):])) else None
            hits = [(taken.start(n), taken.start(1), "takes, and waits before all of it is done") for n in (1, 2)] if taken else []
            if re.match(r"\s*on(?:Op|Player|If)\w*", m[0]) or re.search(r"\b(?:ProtectedAccess|[pP]layer|access)\b", m[0]):   # what the world places for itself is no player's to leave
                hits += [(x.start(), x.start(), "makes what stays when the player is gone") for x in re.finditer(PLACE, m[0])]
            gives = [*(x.start() for x in re.finditer(GIVE, m[0])), *(x.start(1) for x in re.finditer(MOVE, m[0]))] if re.search(FEE, m[0]) else []
            if at := next((n for x in gives if (n := number(m.start() + x)) in lines), 0):
                out.setdefault("sale", (f"{path}:{at}", "sells an item for coins"))
            for own_at, at, what in hits:
                if number(m.start() + own_at) in lines:
                    for case in ("logout", "teleport"):
                        out.setdefault(case, (f"{path}:{number(m.start() + at)}", what))
    return out


def shown(criteria: list) -> set:
    """Which of CASES a change's criteria show, told from their steps, or say in a `without` why not."""
    out, modes = {x["without"] for x in criteria if x.get("without")}, set()
    for x in criteria:
        steps = []   # (tool, arguments, expect), a run_batch's own under what it expects
        for s in x.get("steps", []):
            inner = s.get("arguments", {}).get("steps", []) if s.get("tool") == "run_batch" else [s]
            steps += [(i.get("tool", ""), i.get("arguments", {}), i.get("expect", s.get("expect"))) for i in inner]
        reads = [n for n, (tool, _, expect) in enumerate(steps) if expect and tool.startswith(("get_", "list_"))]
        acts = [n for n, (tool, _, _) in enumerate(steps) if not tool.startswith(("get_", "list_", "wait_", "find_", "set_camera", "walk_to", "type_chat", "relog"))]
        between = lambda n: any(a < n for a in acts) and any(r > n for r in reads)
        for n, (tool, given, expect) in enumerate(steps):
            if tool == "relog" and between(n):
                out.add("logout")
            if tool == "type_chat" and given.get("text", "").startswith("::tele ") and between(n):
                out.add("teleport")
            if n in reads and tool == "get_inventory" and '"itemCount": 28' in json.dumps(expect) and any(n < a < r for a in acts for r in reads):
                out.add("full")
                if any(n < a < r and steps[r][0] in ("get_dialogue", "get_chat_history", "get_widget") for a in acts for r in reads):
                    out.add("sale")
            if n in reads and tool == "get_script_history" and given.get("scriptId") in range(7191, 7199) and {"desktop", "admin"} & set(x.get("on", ["desktop"])):
                out.add("loot")
        if reads:
            modes.add(x.get("quests"))
    return out | ({"quest"} if modes >= set(MODES) else set())


def text(repo, commit: str, since: str, live: str, tool) -> list:
    """[(rule, note)]: a gameval name the code puts together, a direct getReverseMapping, the shapes(), a line added to docs/quirks.md, a document in a content module, a pack
    the cache build does not read, a comment in the raw cache or an npc's config, a number where an npc's param takes a gameval, and a custom gameval still -1 that live, the commit this lands on, has numbered. since: what its own lines are told from. tool: ids.upstream_tool's."""
    lines, out, unset = added(repo, commit, since, tests=True), [], []
    has = lambda what, *at: bool(git(repo.path, "grep", "-lE", what, commit, "--", *at, ok=(0, 1)))
    there = set(git(repo.path, "ls-tree", "-r", "--name-only", since or repo.base, "--", "content").splitlines())
    typed = functools.cache(lambda: {m[2]: m[1] for m in re.finditer(r'\bval \w+: Param(\w+) = param\("(\w+)"', git(repo.path, "grep", "-hE", r"val \w+: Param\w+ = param\(", commit, "--", "*.kt", ok=(0, 1)))})
    for pack in sorted({m[1] for p in lines if (m := re.match(r"(content/(?:[^/]+/)*?(?:[^/]+-)?pack)/(?:build\.gradle\.kts$|src/main/)", p))}):
        if not has(r":\s*PluginPack\(", pack):
            out.append(("upstream/pack-unread", f"{pack} has no PluginPack, so the cache build reads nothing of it -> a class <Module>PluginPack : PluginPack() in its src/main/kotlin"))
    for path in lines:
        if path.startswith("content/") and path.endswith(".md") and path not in there:
            out.append(("upstream/doc-in-module", f"{path} is a document inside a content module -> what a reader needs is in the PR's text, evidence in none of upstream's files"))
        if path == "docs/quirks.md" and lines[path]:
            out.append(("upstream/quirk", f"{path}:{min(lines[path])} adds to the quirks -> make it what the official game does and leave the file alone; a guess is an UNVERIFIED: line where the code makes it"))
        test, data = TEST.search(path), path.endswith(".toml") and (path.startswith(DATA) or path.endswith("npcs.toml"))
        source = show(repo, commit, path) if path.endswith(".kt") or data or ids.is_ids(path) and not test else ""
        say = lambda at, rule, note: (n := source.count("\n", 0, at) + 1) in lines[path] and out.append((rule, f"{path}:{n} {note}"))
        for m in COMMENT.finditer(source) if data else ():
            if m[1]:
                say(m.start(1), "upstream/comment-in-data", "is a comment in the raw cache or an npc's config -> none there; a guess has its UNVERIFIED: line at the code that uses the data, else its place in the PR's list alone")
        section = ""
        for m in re.finditer(r'^\s*(?:\[+([\w.]+)\]+|"?param\.(\w+)"?\s*=\s*(\d+)\b)', source, re.M) if data else ():
            section = m[1] or section
            if m[2] and section == "npc.params" and (kind := typed().get(m[2], "Int")) not in ("Int", "Bool", "Str", "Coord"):
                say(m.start(2), "upstream/param-number", f"gives param.{m[2]}, a {kind}, the number {m[3]} -> its gameval (gameval_search), or a name for it in the module's gamevals.toml")
        if path.endswith(".kt"):
            code, strings = split(source)
            for at, rule, note in shapes(path, code, strings) if test or "/src/main/" in path else ():
                say(at, rule, note)
            if test:
                continue
            for start, end, s in strings:
                full, template = re.match(rf"({TABLES})\.", s), re.search(r"(?<!\\)\$[{A-Za-z_]", s)
                why = ("a template" if template and (full or re.match(r"\s*\.\s*asRSCM\b", code[end:])) or full and re.search(r"%\d*[sd]", s)
                       else "a base plus a suffix" if full and re.match(r"[ \t]*\+(?![+=])", code[end:])
                       else "a startsWith prefix" if full and full.end() < len(s) and re.search(r"\bstartsWith\(\s*$", code[:start][-40:]) else "")
                if why:
                    say(start, "upstream/gameval-built", f'"{s}" is {why} -> write every full name, as a list where there are several')
            for m in re.finditer(r"^(?!\s*import\b).*?\b(getReverseMapping)\b", code, re.M):
                say(m.start(1), "upstream/reverse-mapping", "calls RSCM.getReverseMapping -> a type's .gameval, a row's ...Gameval, or register by the type")
        elif source and ids.is_ids(path):
            table = path.rsplit("/", 1)[-1].removesuffix(".rscm")
            for m in re.finditer(r"^\s*(?:\[gamevals\.([^.\]]+)\]|([^#=\n]+?)\s*=\s*-1)\s*?$", source, re.M):
                table = m[1] or table
                if m[2]:
                    unset.append((lambda note, at=m.start(2), say=say: say(at, "upstream/unnumbered", note), (table, m[2])))
    known = ids.names_at(repo.path, live, tool) if unset else {}
    for tell, name in unset:
        if name in known and (number := tool.preferred_value(known[name])) != -1:
            tell(f"{'.'.join(name)} is still -1 and live has numbered it -> write {number}")
    return out


def held(repo, commit: str, since: str, w: str) -> list:
    """[(rule, note)]: a field that outlives a call and keeps a Player or an Npc, itself, in a collection or in a class of the files
    the commit adds lines to, its own (since) or those of what it builds on, one line of its own on the way. What a field holds is the compiler's word, from the classes in the worktree the check ran in; the
    source names the line and shows a form AGENTS.md allows."""
    lines, own = ({p: n for p, n in kotlin(repo, commit, x).items() if os.path.exists(os.path.join(w, p))} for x in ("", since))   # one live removed since is not in the merge: it keeps nothing
    sources = {p: (lambda s: (s, split(s)[0]))(show(repo, commit, p)) for p in lines}
    fields, classes = {}, {}   # class -> [(field, type, static)]; class -> (its file, made once: injected, or a script)
    for path in lines:
        built = glob.glob(os.path.join(glob.escape(os.path.join(w, path.split("/src/")[0])), "build/classes/kotlin/main/**/*.class"), recursive=True)
        ours = {f: b for f in built if os.path.basename(path).encode() in (b := open(f, "rb").read())}   # its SourceFile
        if not ours and re.search(r"\b(class|object|interface|fun|val|var)\b", sources[path][1]):
            raise CouldNotRun(f"the check left no class of {path} in {w}: nothing says what its fields hold")
        shown = re.split(r"^Compiled from ", subprocess.run(["javap", "-p", *ours], capture_output=True, text=True, check=True).stdout, flags=re.M)[1:] if ours else []
        for raw, one in zip(ours.values(), shown, strict=True):
            head = re.search(r"\b(?:class|interface) ([^\s<{]+)", one)
            if not one.startswith(f'"{os.path.basename(path)}"'):   # it only mentions the file's name
                continue
            classes[head[1]] = path, b"Ljakarta/inject/Inject;" in raw or b"Ljakarta/inject/Singleton;" in raw or bool(re.search(r" extends [\w.$]+Script\b", one))
            fields[head[1]] = [(m[3], m[2], "static " in m[1]) for m in re.finditer(r"^  ((?:[a-z]+ )*)([^()\n]+) ([\w$]+);$", one, re.M)]

    def line(cls, name):
        """Where the commit declares it, 0 where it does not: live's own, or the compiler's."""
        _, code = sources[classes[cls][0]]
        inside = re.search(rf"\b(class|object|interface)\s+{re.split(r'[.$]', cls)[-1]}\b", code)
        m = re.compile(rf"\b(?:val|var)\s+{re.escape(name)}\b").search(code, inside.end() if inside else 0)
        return code.count("\n", 0, m.start()) + 1 if m else 0

    def keeps(type, seen):
        """[(entity, the fields on the way to it)]"""
        name, _, rest = type.replace("? extends ", "").replace("? super ", "").partition("<")
        if m := ENTITY.fullmatch(name):
            return [(m[1], ())]
        if HOLDER.match(name):
            args, depth = [""], 0
            for c in rest[:-1]:
                depth += (c == "<") - (c == ">")
                args = [*args, ""] if c == "," and not depth else [*args[:-1], args[-1] + c]
            found = [x for a in args for x in keeps(a.strip(), seen)]
            return [x for x in found if x[0] == "Player"] if args[0].endswith(".PlayerUid") else found   # upstream's own example keeps a player's Npcs so
        if name in fields and not classes[name][1] and name not in seen:   # one made once answers for its own fields
            seen.add(name)
            return [(e, ((name, f), *way)) for f, t, static in fields[name] if not static and line(name, f) and not allowed(name, f, True) for e, way in keeps(t, seen)]
        return []

    def allowed(cls, name, inner=False):
        code = sources[classes[cls][0]][1]
        x = rf"(?<![\w{'' if inner else '.'}]){re.escape(name)}\b"
        drop = rf"{x}\s*(?:\??\.\s*(?:(?:values|keys|entries)\s*\.\s*)?(?:remove\w*|clear|iterator)\b|-=|=\s*null\b)"
        functions = [(m[2], m[0]) for m in re.finditer(r"^( *)(?:[\w@]+ )*fun [^\n]*?(\w+)\(.*?^\1\}", code, re.M | re.S)]   # upstream's format closes one at its own indent
        dropping = "|".join([drop, *(rf"\b{f}\(" for f, body in functions if re.search(drop, body))])
        return bool(re.search(rf"\b(?:val|var)\s+{re.escape(name)}\b[^=\n]*=[^\n]*(?:\n[^\n]*)?\bWeakHashMap\b", code)
                    or re.search(rf"\bfinally\s*\{{[^}}]*?(?:{dropping})", code)
                    or re.search(rf"\bworldQueues\s*\.\s*add\([^{{\n]*\{{[^}}]*?(?:{dropping})", code)
                    or any("isSlotAssigned" in body and re.search(drop, body) for _, body in functions))
    out = []
    for cls, (path, once) in classes.items():
        for name, type, static in fields[cls]:
            if (once or static) and (at := line(cls, name)) and not allowed(cls, name):
                ways = [(e, ((cls, name), *way)) for e, way in keeps(type, set())]
                hits = [(classes[c][0], n) for _, way in ways for c, f in way if (n := line(c, f)) in own.get(classes[c][0], ())]
                if hits:
                    what = ", ".join(dict.fromkeys(e if len(way) == 1 else f"{e} by {re.split(r'[.$]', way[-1][0])[-1]}.{way[-1][1]}" for e, way in ways))
                    place = (path, at) if (path, at) in hits else hits[0]
                    out.append(("upstream/held-entity", f"{place[0]}:{place[1]} {re.split(r'[.$]', cls)[-1]}.{name} outlives a call and holds {what} -> key it by PlayerUid, or another form of AGENTS.md's \"Never hold a Player or Npc\""))
    return out
