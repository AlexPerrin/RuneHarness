---
slug: client-port-243-world-port-offset
track: client
priority: P2
deps:
- client-port-243
---
# 243.3: connection() ports[0] reads Client +0x30f0, the host string's own place; +0x3108

Seen by client-native-offsets-hand-and-struct-shift (run 657): client/client-port-243 native/src/game.cpp connection() reads host = read_string(c + 0x30f0) and ports[0] = read_at<int32_t>(c + 0x30f0), the same offset. In 242.3 the host string is Client +0x30d8 and ports +0x30f0/+0x30f4; at 243.3 the string moved +0x18 (0x30f0, 13 votes) and ports[1] reads +0x310c, so ports[0] is +0x3108. rematch.py's struct-shift reading (the string handed by address to its callees, anchored 26:18) gives +0x3108 in protmap/243.3/native.tsv at 8d6ad90; the old field vote 0x30f0:18 named the moved string's own place. Done when 243.3's game.cpp:connection reads ports[0] at +0x3108, checked against Ghidra (setWorld) and the live world's port read through devtools.
