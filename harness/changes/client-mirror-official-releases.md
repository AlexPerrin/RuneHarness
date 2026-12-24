---
slug: client-mirror-official-releases
track: harness
priority: P2
---
# Client releases mirror official OSRS Android releases

The user: mirror our release with official releases. Each official OSRS Android build (now 243.2, uploaded 2026-12-08; we ship 242.3) gets a matching client release <OSRS build>-v<ours> and a test server serving its revision. The harness observes the latest official build as a fact (no device contacts Jagex; the base APK comes from the same source the client track already uses), and a newer build than our last release files the port: the server revision (fork cache and protocol) and the client changes (offsets, base APK, repack, release), the server first since up refuses a client of another revision. First instance: 243.2.

## Official builds are read from APKMirror
The user named the source: https://www.apkmirror.com/apk/jagex-games-studio/old-school-runescape/ . Its listing gives the latest official version and upload date (now 243.2, 2026-12-08; then 243.1 11-23, 242.4 11-12, 242.3 11-04). Official builds ship as a BUNDLE (base + split configuration APKs, Jagex-signed, arm64-v8a + x86_64), so the port takes base.apk from the bundle for repack. Note 242.4 was also missed.

## Keep every official client build; derive the RSProx mapping per version efficiently
The user: keep EVERY client version and update; we will need to very efficiently determine the rsprox mapping as it changes every version. Every official build (each minor too: 242.3, 242.4, 243.1, 243.2, ...) is downloaded and archived as found, never replaced or pruned, so any version can be diffed against its predecessor. The RSProx mapping (opcodes, packet layouts, the protocol table progress.py reads) changes every version: each new build gets its mapping derived from the previous one by diffing the archived builds, not by reversing from scratch, and the derivation is fast enough to keep up with weekly builds.
