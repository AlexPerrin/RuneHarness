---
slug: h-nested-agents-visible
track: harness
priority: P3
---
# hd shows each live run's nested agents and background tasks

The orchestrator and the user see one transcript per spawned run (state subagents dir) and 'last moved'. A run's own reader agents and background shell tasks have no file or hd line, so a run 'waiting on its own background work' cannot be inspected: what it waits on, whether it is alive or stuck. Root cause: hd lists runs only, not what each run has spawned. Fix: record each run's nested agents/background tasks (id, kind, started, last moved, transcript or output path) and print them under the run's live line in hd; a test per requirement.
