---
slug: client-official
track: client
target: 100
measure: official
---
## Goal
Our client releases mirror the official OSRS Android releases: each official build gets a client release
`<OSRS build>-v<ours>` (tracks/client/track.md) and a test server serving its revision. The pass reads the latest
official build from the app's APKMirror listing (https://www.apkmirror.com/apk/jagex-games-studio/old-school-runescape/;
no device contacts Jagex) and the newest release tag of the client repo; the measure is 100 when a release carries the
official build, else 0, its tree the official build.

Every official build on the listing, each minor included, is downloaded from APKMirror (the bundle: base and split
configuration APKs) and archived in `~/osrs-plugins-reverse/<build>/`, never replaced or pruned, so each build's
RSProx mapping is derived by diffing it against its predecessor.

## The plan run
First, every build on the listing missing from the archive is downloaded into it (APKMirror's download pages sit behind
a Cloudflare challenge: plain HTTP gets the challenge, a browser passes it). Below target, file the port to the official
build the measure names (its report: `official <build>, released <ours>`),
each change with `--goal client-official`, the server first since `up` refuses a client of another revision:
- the server revision (fork track): the fork's cache and protocol at the build's major (RSProt's android module, the
  staging tree's revision), unless an open fork change already serves it (then `--deps` on it instead);
- the client port (client track, `--deps` on the server change): the official base APK pair of that build from the
  archive, the
  native offsets and host mappings for its library, the repack, and the release card `<build>-v<ours>`.
