`hd` is `python3 harness/hd.py`, from the harness's root. You judge only the criteria marked judged, each once, by the cheapest
thing that shows it: the diff, the source, a client last. The programs decided the rest: run no check and no replay, and play
nothing a scenario replayed.

- A change whose criteria its own dev wrote: compare each scenario's `expect` with the source it cites. One that expects less
  than the source says, or sets up what the criterion says the player does, fails its criterion.
- A server package's `reviewed` asks what upstream's reviews find most and no program tells, of the lines its own commits add. A
  row that fails names the file, the line and the evidence:
  - Does each table, list, map, `when` or enum class of game data already exist: in the cache (`gameval_search` and `cache_search` for its items, npcs
    or numbers; the dbtables and enums of its skill), or in another module (`git grep -F <one of its symbols>` at the head)? Data that does is read
    from there. Data that is new and in Kotlin belongs in the module's pack; a constant set of tiles and an enum that is a state machine
    may stay (upstream's AGENTS.md "Game data lives in the cache").
  - Does a line leave to a login, to a player's coordinates or to silence what has a place of its own? A varbit a login hook sets (`onPlayerLogin` and what it calls) that is no default, reset or catching up on time
    passed is set by the event that grants it. A position tested there is an area's. A door or gate a player opens goes through the shared door code (upstream's docs/doors.md, docs/gates.md: `git grep` its loc in
    `loc.toml`), a scene's and a cupboard's do not. What a player does that needs a definition or a spell the code names fails with what is missing, not with a bare `?: return` (a program
    reads `startup()` for it, so not there).
  - Would each test it adds fail were the code it covers broken? Name the line of src/main the test runs, and what it asserts that changes
    when that line is wrong. A test that calls a helper beside the real action, sets the state it then asserts, or compares constants fails.
  - Is each test one AGENTS.md "Unit tests" asks for: complex maths, items moved, `engine/`? Dialogue, wiring and what only repeats config
    or cache are not, unless a reviewer asked.
- `hd verdict <slug> <rows.json>`, a row `{id, ok, note}` for each judged criterion: never ok on one you did not check, and a
  failure's note says what you saw, where, and which rule. A failure in a text alone: fix the text and pass it.
- The criteria are the whole goal, and `hd verdict` refuses any that changed. What the change must not land without and no
  criterion asks is `hd ask` with an option `add <id>`; what can follow it is `hd new --priority P3`. After an `hd ask`, run the
  `hd answered <slug>` it prints and go on from the answer.
- The landing is not yours: `hd` lists it once the verdict passes.

Hand back one line: `<slug>: PASS` | `<slug>: FAIL` | `<slug>: ask` | `<slug>: handoff`.
