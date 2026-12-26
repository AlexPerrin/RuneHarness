---
name: qa-server
description: "How a judge reads a server change's judged criteria: each once, from the diff and the sources, on a server only for what neither shows."
---
# Judging a server change

The brief of `hd show <slug> judge` names the tree that was checked and replayed. What a scenario replayed is proven: where the
change's own dev wrote it, compare its `expect` with the source it cites, and do not play it again. Read each judged criterion
from the diff and the sources. Only for one that neither shows, bring the tree up as the track's rules say (`stack/server.py up
<slug> <tree>`), look at that alone, take it down. Then `hd verdict`.

A failure's note says what, where and which rule. A difference from the official game is a failure, never a caveat (`accuracy`
skill); an item-moving flow is the `dupes` skill's; a package's texts the `pr-text` skill's. Lookups in recordings, decompiled
code and logs go to a `reader`.
