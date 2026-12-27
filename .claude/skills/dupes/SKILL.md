---
name: dupes
description: "Prove no item-moving flow in a server change can duplicate or lose an item: the dev writes the dupe tests upstream's way and a scenario where a client can show it; a judge reads only a criterion the change marked judged."
---
# Dupes

A flow is any path of the change that moves an item in or out of an inventory, the bank, a shop, a trade, a worn slot or the ground:
in its diff, the `inv*` calls of `api/invtx` and `ProtectedAccess`, `wornUnequip`, `objRepo.add` and `del`, and shop ops. Upstream's rule
is AGENTS.md "Unit tests" (`git show origin/main:AGENTS.md`), read as it stands now.

## The dev: one test class per flow, built like upstream's own (`FoundryRewardTransactionsTest.kt`, `BullBonesTest.kt`)
1. No space: full inventory, bank or slot mid-action → the whole action rolls back.
2. Overflow: a stack at `Int.MAX_VALUE - n + 1` and at exactly `Int.MAX_VALUE - n` → all or nothing.
3. Repeats and races: the action twice in one tick; the source gone between check and take.
4. Accounting: every obj's total (inventory, worn, bank, ground) before and after differs by exactly the intent.

A test asserts totals, not only that nothing threw. A path that cannot occur is one plain line in the commit's body, and in the PR's
when the change is packaged. Test names say the behaviour. Nothing is made public for a test. The test directory is in the scope
criterion's `paths`; `./check` runs the tests of every module the change touches, so no criterion says that they pass.

What a client can show is a scenario: the action with a full inventory, then `get_inventory` expecting what was there before.

## A judge, only where a criterion is judged
Name the flows from the diff, then find each one's four paths in its tests. A missing path, or a test without totals, fails the
criterion, naming the flow. Run no test and replay nothing.
