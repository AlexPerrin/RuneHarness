---
slug: client-android-243-get-revision
track: client
priority: P3
---
# Client.getRevision() is 243 on the 243.3 build

Seen by run 756: AndroidClient.getRevision returns the constant 242 (its comment: build 242.3) while the client is the official 243.3 build, revision 243 (state/live/tree.json); desktop's returns the game revision. Fix: the value follows the build the host hooked (243 on 243.3), not a constant a port can forget. Done when the API probe's row Client.getRevision on the 243.3 client reads 243.
