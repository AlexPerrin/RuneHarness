---
slug: h-official-reads-index
track: harness
priority: P2
goal: client-official
---
# official.py's archive step reads and rewrites the archive's index.tsv

client-reverse-archive-243-rest (branch client/client-reverse-archive-243-rest, tools/protmap/index.py) keeps ~/osrs-plugins-reverse/index.tsv: one row per official build (build by base.apk versionName, revision, arm64 .so sha256, predecessor, archive dir, re/ dirs holding that .so by sha256, protmap records, docs/protocol/<build>.md, module); tools/protmap/re-build.sh rewrites it. Item 6 of that change's definition has tracks/client/official.py's archive step read it: after a build is archived, run python3 ~/osrs-plugins-reverse/tools/protmap/index.py (or import its write()) so the new build has its row, and answer 'already archived' / which directory holds a build from the index rather than by hashing APKs (three runs on 2026-12-24 hashed APKs to learn which build re/243 was). A harness file: a client run cannot commit it.
