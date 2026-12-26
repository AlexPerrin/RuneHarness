---
name: qa-server
description: "How qa judges a server change: every criterion once, from the replay, the diff and the sources, on a server only for the rest; with the standing rows no other skill owns (no-raw-data, playable, style)."
---
# QA, server

`hd show <slug> judge`, then `harness/land.py <slug> --check` (a tree that passed answers at once): its last line names the tree.
What a scenario replayed is proven: compare its steps with the source and do not play it again. Read the other criteria from the
diff and the sources. Only for one that neither shows, bring the tree up as `tracks/fork/track.md` says, look at that alone, take it
down. Then `hd verdict`.

- **no-raw-data**: no game data or raw ids in Kotlin (lists, tables, timings belong in the cache or config); gameval symbols;
  state in varbits and varps. A rule over the whole diff, not where one instance was named.
- **playable**: nothing the change adds needs a command to be done. Read from the diff; the way to the place is not the change's,
  unless it is what the change adds.
- **style**: no added comments or KDoc, nothing public for a test, toggles in the config with a default, no deviation recorded
  instead of fixed. A test is justified only as the dupe test of an item-moving flow (`dupes`), a rule with several input cases,
  each asserted, or a reviewer's request; a test of an interaction, a dialogue or a script's flow is none of these.

Accuracy is the `accuracy` skill's, item-moving flows the `dupes` skill's, a package's texts the `pr-text` skill's. A failure's
note says what, where and which rule. A difference from the official game is a failure, never a caveat. Lookups in recordings,
decompiled code and logs go to a `reader`.
