---
slug: rsprot-cutover-tags-later-versions
track: harness
priority: P2
---
# h-rsprot-module-versioned cutover tags only the module versions existing at cutover, not later published ones that a dev head depends on



## alert 121 fault 610 (×1, first 2026-12-25T04:46:23+00:00)
h-rsprot-module-versioned cutover tagged the module versions existing at 23:14 (android-...93) but not 1.0.0-ALPHA-20261211.94, which fork-revision-243 published at 23:25 under the old flow before the change landed at 23:35; up of fork-revision-243 now stops at 'no tag android-1.0.0-ALPHA-20261211.94' (module commit a28df3b5 on android/243)
