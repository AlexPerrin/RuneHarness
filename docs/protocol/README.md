# Android protocol tables per official build

One file per official OSRS Android build whose tables are derived: `<build>.md` holds the build's protocol tables
(opcode, RSProt prot, size, how it was identified, the client's read or write layout: the RSProt android module's
mapping) and its change from the previous mapped build. The builds come from Google Play
(harness/goals/client-official.md), archived in `~/osrs-plugins-reverse/<build>/` from the build Play serves on.

| Build | Revision | Tables |
|---|---|---|
| 241.1, 241.2, 241.3 | 241 | not derived (not archived) |
| 241.4 | 241 | [241.4.md](241.4.md) (the bootstrap: the hand-made map) |
| 242.1, 242.2 | 242 | not derived (not archived) |
| 242.3 | 242 | [242.3.md](242.3.md) |
| 242.4 | 242 | [242.4.md](242.4.md) |
| 243.1 | 243 | [243.1.md](243.1.md) |
| 243.2 | 243 | [243.2.md](243.2.md) |
| 243.3 | 243 | [243.3.md](243.3.md) |

## The mapping process

The archive is the input and the build is the unit: each build is derived from its predecessor in the archive.
`~/osrs-plugins-reverse/protmap/PROCESS.md` holds one row per build (steps, Ghidra passes, rows by how they were
identified, check failures, native offsets, tooling changed). A change of a version's mapping names its revision in
its slug (fork-android-rsprot-242, fork-revision-243, client-port-243): `hd kpi` counts its cost by that name.

1. **Archive.** The build's bundle (base and split configuration APKs) in `~/osrs-plugins-reverse/<build>/`, never
   replaced. The pass archives each build its Google Play page names (tracks/client/official.py, the client-official
   goal's job); Play serves only the current build, so a build missed while current stays missing.
2. **Reversing workspace.** `tools/protmap/re-build.sh <build> <previous build>` in osrs-plugins-reverse:
   `re/<build>/osclient.so` from the split APK, its Ghidra project `re/<build>/ghidra/osclient` (import with
   auto-analysis and `FixSwitches.java`, then auto-analysis again; each pass timed in `re/<build>/build.log`; kept when
   the .so is unchanged), then `rematch.py`: the previous build's functions matched in this one
   (`re/<build>/match/functions.tsv`), the dispatcher carried into `protmap/<build>/anchors.json`, the client's native
   offsets into `protmap/<build>/native.tsv` and `native.inc`.
3. **Tables.** `tools/protmap/protmap.py all <build>`: extract (size tables, the C->S constructor, the dispatcher and
   every sender decompiled headlessly, each opcode's read or write sequence), match (within a revision at the opcode,
   across revisions by code, then size, widths, hand rows), check (sizes against RSProt, widths, none open, the
   round-trip through the Android codec, the bench against a reference), generate (enum rows, mapping.md).
   When a row is wrong or left open, the first step is `python3 tools/protmap/protmap.py explain <build> <side> <opcode>`
   (side `s2c` or `c2s`; run in an osrs-plugins-reverse checkout of origin/main once extract and match have run for the
   build), never a throwaway `python -c` probe of cparse. It prints:
   - the mapped prot, its size and how it was identified;
   - the code read: an S->C opcode's handler (the dispatcher's case and the functions it calls) or each C->S sender
     found, with its Ghidra address and decompiled file;
   - each parsed field: offset, transform, the first decompiled statements it came from with their line numbers;
   - the round-trip of the codec the server uses against the client's layout: pass, fail or not run with the reason.

   Then fix the module that misread the row (`tools/protmap/README.md` maps them) and regenerate; what the client's
   code leaves open gets a row in `hand.tsv` with its reason.
4. **The doc.** `python3 tracks/client/protocol_doc.py <build> ~/osrs-plugins-reverse/protmap/<build> <previous build>
   ~/osrs-plugins-reverse/protmap/<previous build> > docs/protocol/<build>.md`, a row in the table above.
5. **RSProt module.** `osrs-<rev>-android` in the RSProt checkout rewritten from the tables: the prot enums from the
   size tables, decoders and encoders in the client's field order and transforms, the zone index table and payloads,
   player and NPC extended info; published to the server's `.m2-rsprot` (the fork track's revision change). A build
   whose tables equal its predecessor's needs no new module.
6. **Live check.** The official client of that build logs in and plays on a server built with the module
   (the client track's port change).

## Patterns across builds

- Within a revision opcodes are the server's (one server, one protocol): a row carries at its opcode when its size
  and the client's layout agree. 242.4's tables equal 242.3's and 243.3's equal 243.2's.
- A new revision's first build carries its hand rows to every later build of that revision (243.1: the IF_SETNPCHEAD
  twins and the clan request twins, 4 rows; none after).
- RSProt renames prots between revisions; `protmap/renames.tsv` lists them, and match reads a previous build of
  another revision in this revision's names through it.
- Across revisions opcodes are reshuffled (241.4 -> 242.3: 2 of 147 S->C and 1 of 91 C->S prots keep their opcode, no
  common shift): never carry such a row by opcode; carry it by the handler's code and the size.
- Sizes of surviving prots do not change (0 resized 241.4 -> 242.3): the size table pins most rows before any code is
  read.
- A changed layout arrives as a new versioned prot (OPLOC1 -> OPLOC1_V3, OPLOC6 -> OPLOC6_V1 / _V2): match by base name
  and size against RSProt's newest version.
- Twin handlers that differ in a constant (IF_SETNPCHEAD / _ACTIVE, the model type 2 or 6) tie on code similarity: weigh
  the handler's own constants above its read code.

## The transform vocabulary

The names RSProt's encoders use (`buffer/.../extensions/JagexByteBufExtensions.kt`; `g<name>` reads what `p<name>`
writes), as the layouts in the tables name them and `tools/protmap/cparse.py` derives them from the decompiled C.
`v` is the value, bytes are listed in wire order (`v>>8` = the value's second byte, low = `v & 0xff`). The client is
arm64, little-endian: a plain multi-byte load is the little-endian order.

| Name | Write (wire bytes, in order) | Read | Decompiled shapes the extractor maps to it |
|---|---|---|---|
| p1 | `v` | `b` | a byte read or stored as is |
| p1Alt1 | `v + 128` | `b - 128` | `b ^ 0x80`, `b + 0x80`, `b - 0x80`; a compare against `-0x80` / `-0x7f` |
| p1Alt2 | `-v` | `-b` | a negation of the byte (`-b`, `-(x)` stored); a compare against `-1` |
| p1Alt3 | `128 - v` | `128 - b` | `0x80 - b`, `-b - 0x80`; `c = -0x80 - c` (a negation after the branches join); a compare against `0x7f` |
| p2 | `v>>8`, `v` | big-endian | the bytes combined high first (`b0 << 8 \| b1`); a 2-byte load byte-swapped (`0xff00ff00` masks, `>> 8`) |
| p2Alt1 | `v`, `v>>8` | little-endian | `b0 \| b1 << 8`; a plain 2-byte load |
| p2Alt2 | `v>>8`, `v + 128` | big-endian, low byte -128 | high first, the second byte with the p1Alt1 shape |
| p2Alt3 | `v + 128`, `v>>8` | little-endian, low byte -128 | low first with the p1Alt1 shape, then the high byte |
| p3 | `v>>16`, `v>>8`, `v` | big-endian | bytes at shifts 16, 8, 0 in wire order |
| p3Alt1 | `v`, `v>>8`, `v>>16` | little-endian | shifts 0, 8, 16; a 3-byte load |
| p3Alt2 | `v>>16`, `v`, `v>>8` | middle order | shifts 16, 0, 8 |
| p3Alt3 | `v>>8`, `v>>16`, `v` | middle order | shifts 8, 16, 0 |
| p4 | `v>>24`, `v>>16`, `v>>8`, `v` | big-endian | shifts 24, 16, 8, 0; a 4-byte load byte-swapped |
| p4Alt1 | `v`, `v>>8`, `v>>16`, `v>>24` | little-endian | shifts 0, 8, 16, 24; a plain 4-byte load |
| p4Alt2 | `v>>8`, `v`, `v>>24`, `v>>16` | middle-endian (PDP) | shifts 8, 0, 24, 16 |
| p4Alt3 | `v>>16`, `v>>24`, `v`, `v>>8` | inverse middle-endian | shifts 16, 24, 0, 8 |

Only the 1-byte names and the 2-byte Alt2 / Alt3 carry a value transform; the 3- and 4-byte Alt names are byte orders
only (the extractor names no transform for a 3- or 4-byte field whose bytes carry one). A field whose shape matches
no row stays `w<n>?` (width known, transform not read) until a hand row or the round-trip decides it.
