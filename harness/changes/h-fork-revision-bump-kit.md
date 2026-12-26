---
slug: h-fork-revision-bump-kit
track: harness
priority: P2
---
# Fork revision bump: one written procedure and a revision handshake probe in the fork track

The user's word (2026-12-24, while watching the 243 runs): add the optimizations. Two seen in fork-revision-243:
1. Handshake probe. QA run 598 wrote a scratchpad socket script (js5.py: JS5 init opcode 15 + int revision + 16 zero bytes to the up server's game port, for 242 and 243, reading the reply) to check that the server accepts its revision and refuses another. Every revision bump needs this. The fork track gets it as one command (a track.sh verb or tracks/fork/server/handshake.py <port> <revision>...: JS5 and login init per revision, printing accepted or the refusal code), named in tracks/fork/track.md and used by the fork revision change's criteria instead of a per-run script.
2. Procedure. Dev run 594 rebuilt the revision-bump steps by reading four old change definitions (fork-android-rsprot-242-*, fork-staging-merges-main-242, -599c8b7); docs/protocol/README.md covers only the client side's mapping. tracks/fork/track.md (or the doc that owns it) states the server side of a revision bump once, in order: FileStore and RSProt versions upstream main pins, staging merge, the android RSProt module (generated per client-reverse-archive-243, checked with its check-module), gamevals, desktop RuneLite and RSProx for the revision, the handshake probe, the up.
Done when the probe passes on the 243 up (243 accepted, 242 refused) from one command with a test, and the procedure is written where the next bump's dev reads it, each step naming its tool.
