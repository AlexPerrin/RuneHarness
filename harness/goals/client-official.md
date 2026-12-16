---
slug: client-official
track: client
target: 100
measure: official
---
## Goal
Our client releases mirror the official OSRS Android releases: each official build gets a client release
`<OSRS build>-v<ours>` (tracks/client/track.md) and a test server serving its revision. The pass reads the latest
official build from the app's Google Play page (https://play.google.com/store/apps/details?id=com.jagex.oldscape.android;
no device contacts Jagex) and the newest release tag of the client repo; the measure is 100 when a release carries the
official build, else 0, its tree the official build.

Every official build the pass sees is archived in `~/osrs-plugins-reverse/<build>/` (base.apk and its configuration
splits), never replaced or pruned, so each build's RSProx mapping is derived by diffing it against its predecessor: the
pass's measure job `<build>:archive` runs tracks/client/official.py, which downloads the split APKs from Google Play
with apkeep and the user's account (`~/.config/osrs-harness/google-play.ini`, outside every repo) and verifies each one
Jagex-signed and the base's versionName equal to the build before archiving it. Play serves only the current build:
one missed while it was current stays missing. A failed download is an alert (`hd regate client-official` once fixed).

## The plan run
The archive of the build comes first (the pass's job above). Below target, file the port to the official
build the measure names (its report: `official <build>, released <ours>`),
each change with `--goal client-official`, the server first since `up` refuses a client of another revision:
- the server revision (fork track): the fork's cache and protocol at the build's major (RSProt's android module, the
  staging tree's revision), unless an open fork change already serves it (then `--deps` on it instead);
- the client port (client track, `--deps` on the server change): the official base APK pair of that build from the
  archive, the native offsets and host mappings for its library, the repack, and the release card `<build>-v<ours>`;
  its protocol tables in docs/protocol/<build>.md by the process of docs/protocol/README.md.
