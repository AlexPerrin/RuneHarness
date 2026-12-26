---
slug: h-client-up-pipefail-grep
track: harness
priority: P2
---
# client track.sh up fails a mapped port at random (grep -q in a pipe under pipefail)

Run 695: tracks/client/track.sh boot's 'A reverse --list | grep -qF' under set -o pipefail: grep -q exits at the first match while the writer still writes, the pipeline returns SIGPIPE and up says 'adb reverse did not map tcp:8443 to tcp:8084'. Seen once in 4 runs of tracks/client/test_track.py (test_up_seeds_before_the_apps_start_and_browser_skips_it; state/h-explain-in-protocol-docs/client-tools.log); the pipeline alone misses 5 of 8000. It can fail any gate's client-tools row and a real mobile up. Done when no track script's check reads a command through a pipe into an early-exiting grep under pipefail, with a test.

## alert 128 fault 695 (×1, first 2026-12-25T18:33:49+00:00)
tracks/client/track.sh:176 (boot) fails a mapped port at random: 'A reverse --list | grep -qF' under set -o pipefail; grep -q exits at the first match while A's printf still writes the later lines, so the pipeline returns SIGPIPE and up says 'adb reverse did not map tcp:8443 to tcp:8084'. Seen once in 4 observed-or-later runs of tracks/client/test_track.py (test_up_seeds_before_the_apps_start_and_browser_skips_it; state/h-explain-in-protocol-docs/client-tools.log; the 2 reruns passed); the same pipeline alone misses 5 of 8000. It can fail any gate's client-tools row and a real mobile up. Fix: capture A's output first, then match it (the other 'A ... | grep -q' lines too). Not caused by this docs-only head.
