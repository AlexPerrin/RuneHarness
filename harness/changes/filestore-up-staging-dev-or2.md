---
slug: filestore-up-staging-dev-or2
track: harness
priority: P2
---
# filestore track.sh up: staging build resolves dev.or2 only from the head's Maven dir, so a version-bumping FileStore change cannot build staging



## alert 116 fault 585 (×1, first 2026-12-25T00:53:06+00:00)
tracks/filestore/track.sh up builds the fork's staging with FILESTORE=<head>; filestore.init.gradle resolves dev.or2 exclusively from the head's Maven dir, so a FileStore change that bumps the version (filestore-staging-merges-main-309: 3.0.9 vs staging's or2 = 3.0.8) cannot be up'd: judged instead from a fork build of upstream main 8e0825edb (or2 3.0.9) with the head, up with 0 desktops (desktops are revision 242)
