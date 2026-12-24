---
slug: h-client-seed-criteria-no-apk-change
track: harness
priority: P2
---
# Client seed criteria demand an APK build and mobile run of a change that touches no APK input



## alert 92 fault 449 (×1, first 2026-11-11T05:47:32+00:00)
client seed criteria check-probe, check-evidence and check-log demand an APK build and a mobile run (api-probe.tsv built at HEAD, a logcat/devtools file) of a change that touches no APK input: client-protmap-per-revision changes only tools/protmap/ and protmap/, which the APK never contains; check_probe exempts docs/ alone
