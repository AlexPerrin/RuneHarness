---
slug: h-successor-view-replays-history
track: harness
priority: P2
---
# A successor orchestrator's first hd replays the whole event history

A new session row starts with seen_event 0 (hook.session_start), so hd.view prints every ended, landed, alert and decide event since the first: the orchestrator started 2026-12-25T19:38Z after a drain got 149 KB (729 ended, 268 landed, 131 alert, 19 decide lines, no alert or ask open), which fills the successor's context and shows settled alerts and decides as if they were to act on. Its predecessor had seen through event 10726. Done when a new orchestrator (and driver) session's first hd prints only the events no earlier session of its role has been shown, plus what is still open, with a test.
