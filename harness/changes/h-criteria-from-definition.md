---
slug: h-criteria-from-definition
track: harness
priority: P1
---
# A change's criteria come from its definition on every track, and a section added after the submission reopens it

The user's word (2026-12-24). client-reverse-archive-243 (client track, a tools-only change: protmap, rematch, re-build.sh) carries only the client track's six seed criteria (repack-log, mobile-evidence, probe, network-qa, state-doc, progress), all about an APK; none tests its definition. Run 595 submitted 6fccc87 without 8 of its sections (the RSProt generator, check-module, the archive index, extinfo, parallel builds, round-trip coverage, the transform table, build names), and nothing would fail it: the gate would ship it done. Two causes in harness/decide.py:
1. criteria_due() runs QA mode criteria only for upstream (server) tracks; a client or harness change's criteria are its track's seeds alone, which test the track's artifact, not what the change was asked for, and on a change with no APK input they demand APK work that does not apply (alert 92's h-client-seed-criteria-no-apk-change is the same cause).
2. A section added with hd new --on after the submission (C.L.appended_since) only enters the input of a rerun some other reason starts (outdated() returns None when 'why' is empty), so a passing submission ships past it.
Fix at the root: every change gets judged criteria from its definition before its code (QA mode criteria on every track; the seed criteria only where the change touches what they test), each appended section adds or reopens criteria (the QA criteria run again on a new section), and a section appended since the submission is itself a reason the dev runs again. Done when, replayed on tonight's ledger, client-reverse-archive-243 has a criterion per section, its submission 6fccc87 does not ship, and a tools-only client change is not asked for APK evidence; tests per guard touched; docs/ARCHITECTURE.md's guards updated.
