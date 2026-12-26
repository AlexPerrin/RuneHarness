# Harness track

Changes to this repo. Your worktree is `.worktrees/<slug>` on branch `harness/<slug>`, from the branch the loop runs from.
A test for each requirement touched, in `tests/`, over a sandbox of real git repos (`tests/sandbox.py`), never a fake of the
harness's own parts. `./check [name part]` runs them; `harness/land.py <slug> --check` runs it on your branch merged with live.
Then `hd ready`.

Update docs/REQUIREMENTS.md and docs/ARCHITECTURE.md with what the change makes true, each fact once, in the document that owns it.
A rule goes in code or a check before it goes in an agent's definition or a track's rules.

## Criteria
- scope: `paths`, the modules, tests and documents the definition names.
- What the change makes true is a test: name it in a criterion with `paths` holding its file. The check runs it.
- `judged` only: that the change removes its cause, where the definition names one, with no special case left beside it.
