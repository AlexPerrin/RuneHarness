---
slug: h-devtools-friends-ignore-content
track: harness
priority: P2
---
# devtools list_friends and list_ignore answer without the MCP content wrapper

Seen by run 687: list_friends and list_ignore answer {count, friends|ignored} as the bare result with no MCP content wrapper (get_status and the others have one), so osrs-devtools-mobile shows no output; the data itself is right through tools/devtools_mcp.py --call. Done when every devtools tool's result is wrapped the same way, with a test.

## alert 127 fault 687 (×1, first 2026-12-25T18:29:02+00:00)
devtools list_friends and list_ignore answer {count, friends|ignored} as the bare result with no MCP content wrapper (get_status and the others have one), so osrs-devtools-mobile shows no output; the data itself is right through tools/devtools_mcp.py --call
