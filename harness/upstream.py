"""What upstream's AGENTS.md refuses that a program can see, on the lines a change with a feature adds to upstream main
(docs/ARCHITECTURE.md "Land"). text(): read from the commit, before anything is built. held(): who keeps a Player or an Npc, read
from the classes the check compiled. Tests are left out, as upstream's checkGamevals leaves them out."""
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


def text(repo, commit: str, since: str, live: str, tool) -> list:
    """[(rule, note)]: a gameval name the code puts together, a direct getReverseMapping, and a custom gameval still -1 that live,
    the commit this lands on, has numbered. since: what its own lines are told from. tool: ids.upstream_tool's."""
    lines, out, unset = added(repo, commit, since), [], []
    for path in lines:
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
