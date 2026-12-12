---
slug: client-official
track: client
target: 100
measure: official
---
## Goal
Our client releases mirror the official OSRS Android releases: each official build gets a client release
`<OSRS build>-v<ours>` (tracks/client/track.md) and a test server serving its revision. The pass reads the latest
official build from the app's Google Play page (no device contacts Jagex) and the newest release tag of the client
repo; the measure is 100 when a release carries the official build, else 0, its tree the official build.

## The plan run
Below target, file the port to the official build the measure names (its report: `official <build>, released <ours>`),
each change with `--goal client-official`, the server first since `up` refuses a client of another revision:
- the server revision (fork track): the fork's cache and protocol at the build's major (RSProt's android module, the
  staging tree's revision), unless an open fork change already serves it (then `--deps` on it instead);
- the client port (client track, `--deps` on the server change): the official base APK pair of that build from the
  source the client track already uses (the user's Play install: an `hd ask` for the pair names the build), the
  native offsets and host mappings for its library, the repack, and the release card `<build>-v<ours>`.
