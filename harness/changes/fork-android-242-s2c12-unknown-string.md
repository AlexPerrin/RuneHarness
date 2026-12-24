---
slug: fork-android-242-s2c12-unknown-string
track: fork
priority: P2
---
# RSProt Android 242: server->client opcode 12 is UNKNOWN_STRING, not dead

Found by tools/protmap (client-protmap-per-revision, osrs-plugins-reverse 629c4a2, protmap/242/check.md bench): the official Android 242 client's dispatcher (Ghidra 0x5487d4) has a case for S->C opcode 12 (size VAR_BYTE) that reads one string (FUN_00593ab4) and drops it, which is RSProt's UNKNOWN_STRING. The osrs-242-android module from fork-android-rsprot-242 (~/src/rsprot-242, AndroidGameServerProt.kt:27) has OP_12(12, Prot.VAR_BYTE) // dead: no handler in the 242 dispatcher, so the server can never send UNKNOWN_STRING to an Android 242 client. Every other opcode of the module (153 S->C, 110 C->S) agrees with protmap/242/mapping.tsv. Fix: UNKNOWN_STRING(12, Prot.VAR_BYTE) and its encoder in the Android module.
