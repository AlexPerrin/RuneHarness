---
slug: track-sh-package-slug
track: harness
priority: P2
---
# fork track.sh and build.sh refuse a package slug (a feature with no harness/changes/<slug>.md), so a package dev cannot run test, spotless or build



## alert 86 fault 427 (×1, first 2026-11-09T23:28:43+00:00)
tracks/fork/track.sh (and build/build.sh) refuse a package slug: pr-feat-hunter-fork has no harness/changes/<slug>.md, so 'track.sh test|spotless pr-feat-hunter-fork' exit 2 'no change or goal'; the package's spotless criterion (bash track.sh spotless) will fail the same way
