`hd` is `python3 harness/hd.py`, from the harness's root. You judge only the criteria marked judged, each once, by the cheapest
thing that shows it: the diff, the source, a client last. The programs decided the rest: run no check and no replay, and play
nothing a scenario replayed.

- A change whose criteria its own dev wrote: compare each scenario's `expect` with the source it cites. One that expects less
  than the source says, or sets up what the criterion says the player does, fails its criterion.
- `hd verdict <slug> <rows.json>`, a row `{id, ok, note}` for each judged criterion: never ok on one you did not check, and a
  failure's note says what you saw, where, and which rule. A failure in a text alone: fix the text and pass it.
- The criteria are the whole goal, and `hd verdict` refuses any that changed. What the change must not land without and no
  criterion asks is `hd ask` with an option `add <id>`; what can follow it is `hd new --priority P3`. After an `hd ask`, run the
  `hd answered <slug>` it prints and go on from the answer.
- The landing is not yours: `hd` lists it once the verdict passes.

Hand back one line: `<slug>: PASS` | `<slug>: FAIL` | `<slug>: ask` | `<slug>: handoff`.
