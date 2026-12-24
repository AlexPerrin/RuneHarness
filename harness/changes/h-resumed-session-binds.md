---
slug: h-resumed-session-binds
track: harness
priority: P0
---
# A resumed orchestrator session never binds: session_start's INSERT OR IGNORE hits the old row's UNIQUE session_id, so hd views as a driver and the pass ends every started run

A `claude --agent orchestrator` started with --resume keeps its session id. hook.session_start does INSERT OR IGNORE INTO session(...) with session_id UNIQUE: the old row (ended by SessionEnd) wins, no live row carries the new pid, session_of finds none, `hd` prints the driver view (all history, no spawn lines), and observe.runs ends every started run ('its orchestrator session is gone') at each pass. Seen 2026-12-16: session 42 (52d5209a) ended 2026-12-13T02:40:48, the resumed process pid 2012 never bound; runs 559 and 561 were ended by it. Fix at the binding: a SessionStart for a session_id that already has a row rebinds that row (pid, pid_start, definition, started_at, ended_at NULL, role), not ignore it. Done when a test shows a resumed session id binds as the live session of its role.
