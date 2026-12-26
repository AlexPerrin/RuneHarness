---
slug: h-gate-tests-read-live-state
track: harness
priority: P2
---
# the harness gate failed twice on one tree with different tests: fork-tools and client-tools results vary between attempts

Gate of h-measure-probe-wait-ends-on-logout, tree 6a2d4d7b99c3, both attempts in state/h-measure-probe-wait-ends-on-logout/gate-6a2d4d7b99c3.log.
Attempt 1: client-tools test_boot_pushes_the_changes_own_devtools_jar failed (0 != 1), fork-tools passed. Attempt 2: client-tools passed, fork-tools had 5 failures and 1 error: at least four show build keys with an unexpected FileStore suffix _f0edd1b0b6b02 (BuildAttempts, Central x2, Snapshot), test_runs_the_touched_modules_tests_and_spotless_with_the_copys_git_readable fails with 'environment: line 35: self: unbound variable', and test_the_spotless_row_fails_on_old_lint_in_a_touched_file with FileNotFoundError on its tasks file.
Suspected, not traced: the tests read something of the live environment or state (a FILESTORE composite) that differed between the attempts. Find the root cause of each. Done when the fork-tools and client-tools suites give the same result on the same tree whatever the caller's environment and the live state hold, with a test that runs them under a set FileStore composite.

## alert 125 fault gate:6a2d4d7b99c3956e7d1e10e684946717f986155e:harness-1 (×1, first 2026-12-25T17:05:22+00:00)
gate 6a2d4d7b99c3 failed twice, differently: client-tools (FAILED (failures=1)) / fork-tools (FAILED (failures=5, errors=1))
