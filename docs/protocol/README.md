# Android protocol tables per official build

One file per official OSRS Android build whose tables are derived: `<build>.md` holds the build's protocol tables
(opcode, RSProt prot, size, how it was identified, the client's read or write layout: the RSProt android module's
mapping) and its change from the previous mapped build. The builds come from Google Play
(harness/goals/client-official.md), archived in `~/osrs-plugins-reverse/<build>/` from the build Play serves on.

| Build | Revision | Tables |
|---|---|---|
| 241.1, 241.2, 241.3 | 241 | not derived |
| 241.4 | 241 | [241.4.md](241.4.md) (the bootstrap: the hand-made map) |
| 242.1, 242.2 | 242 | not derived |
| 242.3 | 242 | [242.3.md](242.3.md) |
| 242.4 | 242 | not derived |
| 243.1, 243.2 | 243 | not derived (fork-revision-243) |

## The mapping process

As run for 242.3; each new build repeats it. A change of a version's mapping names its revision in its slug
(fork-android-rsprot-242, fork-revision-243, client-port-243): `hd kpi` counts its cost by that name.

1. **Archive.** The build's bundle (base and split configuration APKs) in `~/osrs-plugins-reverse/<build>/`, never
   replaced. The pass archives each build its Google Play page names (tracks/client/official.py, the client-official
   goal's job); Play serves only the current build, so a build missed while current stays missing.
2. **The .so.** `lib/arm64-v8a/liblibs.hal.system.osclient.so` from the split APK to
   `~/osrs-plugins-reverse/re/<rev>/osclient.so`; a Ghidra project for it beside it (the reverse skill: import,
   auto-analyse, `FixSwitches.java`, auto-analyse again).
3. **Anchors.** `~/osrs-plugins-reverse/protmap/<rev>/anchors.json`: the .so, the project, the packet dispatcher's
   address, the RSProt checkout, the previous revision, the reference map if one exists.
4. **Tables.** `tools/protmap/protmap.py all <rev>` in osrs-plugins-reverse: extract (size tables, the C->S
   constructor, the dispatcher and every sender decompiled headlessly, each opcode's read or write sequence), match
   (size, field widths, carry-over from the previous revision by code similarity and menu op, then hand rows), check
   (sizes against RSProt, widths, none open, the round-trip through the Android codec, the bench against a reference),
   generate (enum rows, mapping.md). What stays open gets a row in `hand.tsv` with its reason, until check is green.
5. **The doc.** `python3 tracks/client/protocol_doc.py <build> ~/osrs-plugins-reverse/protmap/<rev> <previous build>
   ~/osrs-plugins-reverse/protmap/<previous rev> > docs/protocol/<build>.md`, a row in the table above.
6. **RSProt module.** `osrs-<rev>-android` in the RSProt checkout rewritten from the tables: the prot enums from the
   size tables, decoders and encoders in the client's field order and transforms, the zone index table and payloads,
   player and NPC extended info; published to the server's `.m2-rsprot` (the fork track's revision change).
7. **Live check.** The official client of that build logs in and plays on a server built with the module
   (the client track's port change).

## Patterns across builds

- Opcodes are reshuffled every revision (241.4 -> 242.3: 2 of 147 S->C and 1 of 91 C->S prots keep their opcode, no
  common shift): never carry a row by opcode; carry it by the handler's code and the size.
- Sizes of surviving prots do not change (0 resized 241.4 -> 242.3): the size table pins most rows before any code is
  read.
- A changed layout arrives as a new versioned prot (OPLOC1 -> OPLOC1_V3, OPLOC6 -> OPLOC6_V1 / _V2): match by base name
  and size against RSProt's newest version.
- Twin handlers that differ in a constant (IF_SETNPCHEAD / _ACTIVE, the model type 2 or 6) tie on code similarity: weigh
  the handler's own constants above its read code.
