---
slug: h-client-test-boot-flaky
track: harness
priority: P2
deps:
- h-client-up-pipefail-grep
---
# two client boot tests in test_track.py fail intermittently

Run 701 at c63a9ed (no client file changed): one full run of tracks/client/test_track.py failed test_an_emulator_gone_while_booting_ends_up_and_down_restores_nothing and test_boot_pushes_the_changes_own_devtools_jar; the next full run passed, as did both alone and at base 6b158c0. The assertion text was not kept. Both drive boot, where h-client-up-pipefail-grep's 'grep -q' pipeline fails at random (same file): check after it lands whether that is the cause (repeat the two tests until the failure is read, or the count shows it gone). Done when the cause is named and fixed, or the failure is shown to be the one h-client-up-pipefail-grep fixed.

## alert 129 fault 701 (×1, first 2026-12-25T18:45:04+00:00)
tracks/client/test_track.py is intermittent: at c63a9ed (no client file changed) one full run failed test_an_emulator_gone_while_booting_ends_up_and_down_restores_nothing and test_boot_pushes_the_changes_own_devtools_jar; the next full run passed, as did both tests alone twice and at base 6b158c0. The failing run's assertion text was not kept; cause not found
