---
slug: h-protocol-docs-per-build
track: harness
priority: P2
goal: client-official
deps:
- client-reverse-archive-243
---
# docs/protocol and the reverse skill describe the per-build process client-reverse-archive-243 built; docs/protocol/242.4.md to 243.3.md land

client-reverse-archive-243 (client repo, branch client/client-reverse-archive-243) made the archive the input and the build the unit: tools/protmap/re-build.sh <build> <previous build> (the .so, the Ghidra project: import, auto-analysis, FixSwitches.java, auto-analysis, each pass timed; then rematch.py: function matching, the dispatcher into protmap/<build>/anchors.json, the native offsets into protmap/<build>/native.tsv and native.inc) and tools/protmap/protmap.py all <build>; protmap/PROCESS.md has the per-build table. Its definition also names two harness files a client run cannot commit:
1. docs/protocol/README.md: the mapping process per build (archive -> re-build.sh -> protmap.py all -> protocol_doc.py), steps 2-4 replaced by the two commands; the table rows 242.4, 243.1, 243.2, 243.3 linked; the patterns: within a revision opcodes are the server's, so a row carries at its opcode when size and layout agree (243.3's tables equal 243.2's, 242.4's equal 242.3's); a new revision's first build carries its hand rows (243.1: the IF_SETNPCHEAD and clan request twins) to every later build; RSProt renames between revisions in protmap/renames.tsv.
2. docs/protocol/<build>.md for 242.4, 243.1, 243.2, 243.3: generated, in evidence/client-reverse-archive-243/protocol/ (python3 tracks/client/protocol_doc.py <build> ~/osrs-plugins-reverse/protmap/<build> <previous build> ~/osrs-plugins-reverse/protmap/<previous build>, once the branch lands); protocol_doc.py writes 'Revision <build>' in the first line, which should name the build and its revision (243.3, revision 243).
3. .claude/skills/reverse/SKILL.md 'Rebuilding the project' : tools/protmap/re-build.sh <build> <previous build> replaces the by-hand import/swap; projects per build in re/<build>/ghidra/osclient (program osclient.so); re/<build>/match/functions.tsv maps the previous build's functions (ELF) to this one's, flagged changed where the code differs; protmap/<build>/native.tsv carries the native offsets. The client repo's own copy of the skill (.claude/skills/reverse/SKILL.md in osrs-plugins-reverse) is a stale duplicate: removing it there is a client change.

## The transform vocabulary table
The user's word via client-reverse-archive-243 (2026-12-24): docs/protocol/README.md states the transform vocabulary once in a table: each name (p1, p1Alt1..p4Alt3, the byte orders), the byte-level operation on write and on read, and the decompiled shapes the extractor maps to it ('c = -0x80 - c', a negation after the branches join, a byte-swapped short), so dev, QA and the extractor share it; three runs (594, 604 and one QA) grepped RSProt's JagByteBuf.kt for it on 2026-12-24.
