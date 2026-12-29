"""What upstream's AGENTS.md and its reviews refuse that a program can see, on the lines a change with a feature adds to upstream main
(docs/ARCHITECTURE.md "Land"). text(): read from the commit, before anything is built. held(): who keeps a Player or an Npc, read
from the classes the check compiled. unmarked(): a package whose text lists guesses its code does not mark. Tests are left out, as upstream's checkGamevals leaves them out."""
import glob
import os
import re
import subprocess

import ids
from facts import git
from room import CouldNotRun

TABLES = "|".join(("area", "bas", "category", "clientscript", "component", "content", "controller", "currency", "dbcol", "dbrow", "dbtable", "enum", "font", "headbar", "hitmark",
                   "hunt", "interface", "inv", "jingle", "loc", "mesanim", "midi", "models?", "npc", "obj", "param", "projanim", "queue", "seq", "spotanim", "stalk", "stat",
                   "struct", "synth", "timer", "varbit", "varcon", "varn", "varnpc", "varobj", "varp", "walktrigger"))
ENTITY = re.compile(r"org\.rsmod\.game\.entity\.(Player|Npc|PathingEntity)")
HOLDER = re.compile(r"java\.util\.(?!function\.|Comparator)|it\.unimi\.dsi\.fastutil\.|kotlin\.(Pair|Triple)$")   # what keeps what its type arguments name


ITEMS = re.compile(r"\b(invAdd\w*|objRepo|ObjRepository|InvObj)\b")   # a file that hands out items: a weighted pick of an attack or a task is no loot
VALUE = r"(?:[§¶]+|-?\d[\w.]*|true|false|(?:\w+\.)*[A-Z][A-Z0-9_]*)"   # § a gameval's literal, ¶ another string, as shapes() marks them: a constant, no call and no lambda
PAIR = re.compile(rf"\s*{VALUE}\s+to\s+{VALUE}\s*")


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


def added(repo, commit: str, since: str = "") -> dict:
    """file -> the lines a commit adds to `since`, else to what it started from of upstream main, tests left out."""
    out, file = {}, ""
    for line in git(repo.path, "diff", "-U0", "--no-color", "--no-ext-diff", "--no-renames", "--diff-filter=d", *([since, commit] if since else [f"{repo.base}...{commit}"])).splitlines():
        if line.startswith("+++ b/"):
            file = line[6:].rstrip("\t")
        elif (m := re.match(r"@@ -\S+ \+(\d+)(?:,(\d+))? @@", line)) and not re.search(r"/src/(test|integration)\w*/", file):
            out.setdefault(file, set()).update(range(int(m[1]), int(m[1]) + int(m[2] or 1)))
    return out


def kotlin(repo, commit: str, since: str = "") -> dict:
    """The Kotlin of added() that a module compiles: file -> its lines."""
    return {p: lines for p, lines in added(repo, commit, since).items() if p.endswith(".kt") and "/src/main/" in p and lines}


def show(repo, commit: str, path: str) -> str:
    return subprocess.run(["git", "-C", repo.path, "cat-file", "blob", f"{commit}:{path}"], capture_output=True, text=True, check=True).stdout


def shapes(path: str, code: str, strings: list):
    """(offset, rule, note) of each form in a main source file that upstream's reviews refuse: split()'s code and strings."""
    for m in re.finditer(r"\bby\s+lazy\b", code):
        yield m.start(), "upstream/lazy", "by lazy puts a missing row's error off until a player meets it -> resolve it in startup(), or in a plain val; what an object made in play may never need is a function"
    if ITEMS.search(code):
        for m in re.finditer(r"\bvar (\w+)(?:: Int)? = (0\b(?![.\d])|[^\n]*(?:\n[^\n]*)?\b(?:random|nextInt|roll)\w*\b)", code):   # a bound that grows, or a roll that shrinks, by each weight
            x, near = m[1], code[m.end():m.end() + 500]
            end = re.search(rf"\b{x} \+= [^\n]+[\s\S]*?(?:\w+ <=? {x}\b|\b{x} >=? \w+)" if m[2] == "0" else rf"\b{x} -= [^\n]+[\s\S]*?\b{x} <=? 0\b", near)
            if end and (m[2] != "0" or re.search(r"random|nextInt|\broll", code[max(0, m.start() - 300):m.end() + end.end()])):
                yield m.start(), "upstream/own-roll", f"{x} is a weighted roll of its own -> a table of the drop table system (upstream's docs/drops.md), rolled there"
    if not re.search(r"[/-]pack/src/", path):
        marked = list(code)   # the strings back at their offsets, as what they are
        for start, end, s in strings:
            marked[start:end] = ("§" if re.fullmatch(rf"(?:{TABLES})\.\w+", s) else "¶") * (end - start)
        marked = "".join(marked)
        for m in re.finditer(r"\bmapOf\s*(?:<[^()]*>\s*)?\(", marked):
            entries, depth, at = [""], 1, m.end()
            while at < len(marked):
                c, at = marked[at], at + 1
                depth += (c in "([{") - (c in ")]}")
                if not depth:
                    break
                entries = [*entries, ""] if c == "," and depth == 1 else [*entries[:-1], entries[-1] + c]
            entries = [e for e in entries if e.strip()]
            if sum(e.lstrip().startswith("§") for e in entries) > 1 and all(map(PAIR.fullmatch, entries)):
                yield m.start(), "upstream/data-in-kotlin", "a map of gamevals to constants is game data -> the cache's own enum or table where it has one (gameval_search), else an [[enum]] of the module's pack, read by its generated accessor"


def unmarked(repo, commit: str, since: str, body: str) -> bool:
    """A PR's text lists guesses, and no line of its own says UNVERIFIED: where one is."""
    if not re.search(r"^\*\*Guesses[^*\n]*\*\*[:.\s]*+(?!none\b|no\b)\S", body, re.M | re.I):
        return False
    for path, lines in added(repo, commit, since).items():
        if lines and path.endswith((".kt", ".toml")):
            source = show(repo, commit, path).split("\n")
            if any(re.search(r"(?://|#) UNVERIFIED: .*\w", source[n - 1]) for n in lines):
                return False
    return True


def text(repo, commit: str, since: str, live: str, tool) -> list:
    """[(rule, note)]: a gameval name the code puts together, a direct getReverseMapping, the shapes(), a line added to docs/quirks.md, and
    a custom gameval still -1 that live, the commit this lands on, has numbered. since: what its own lines are told from. tool: ids.upstream_tool's."""
    lines, out, unset = added(repo, commit, since), [], []
    for path in lines:
        if path == "docs/quirks.md" and lines[path]:
            out.append(("upstream/quirk", f"{path}:{min(lines[path])} adds to the quirks -> make it what the official game does and leave the file alone; a guess is an UNVERIFIED: line where the code makes it"))
        source = show(repo, commit, path) if path.endswith(".kt") or ids.is_ids(path) else ""
        say = lambda at, rule, note: (n := source.count("\n", 0, at) + 1) in lines[path] and out.append((rule, f"{path}:{n} {note}"))
        if path.endswith(".kt"):
            code, strings = split(source)
            for start, end, s in strings:
                full, template = re.match(rf"({TABLES})\.", s), re.search(r"(?<!\\)\$[{A-Za-z_]", s)
                why = ("a template" if template and (full or re.match(r"\s*\.\s*asRSCM\b", code[end:])) or full and re.search(r"%\d*[sd]", s)
                       else "a base plus a suffix" if full and re.match(r"[ \t]*\+(?![+=])", code[end:])
                       else "a startsWith prefix" if full and full.end() < len(s) and re.search(r"\bstartsWith\(\s*$", code[:start][-40:]) else "")
                if why:
                    say(start, "upstream/gameval-built", f'"{s}" is {why} -> write every full name, as a list where there are several')
            for m in re.finditer(r"^(?!\s*import\b).*?\b(getReverseMapping)\b", code, re.M):
                say(m.start(1), "upstream/reverse-mapping", "calls RSCM.getReverseMapping -> a type's .gameval, a row's ...Gameval, or register by the type")
            for at, rule, note in shapes(path, code, strings) if "/src/main/" in path else ():
                say(at, rule, note)
        elif source:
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
    lines, own = kotlin(repo, commit), kotlin(repo, commit, since)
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
