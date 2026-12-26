---
slug: client-docs-build-243
track: client
priority: P3
---
# README.md, docs/releasing.md and source comments name build 243.3

Seen by qa run 765 of client-port-243: store.sha256 pins the 243.3 pair, but README.md line 61 tells the reader to supply build 242.3 and docs/releasing.md says 242.3 at present and a revision-242 server. native/src/game.h's sprite array comment names Client +0x2548/+0x24f8 (the code reads pointers at +0x2560/+0x2508), and AndroidClient.java's comments keep 242.3 addresses. Done when each names 243.3's value, or points to protmap/243.3/native.tsv.
