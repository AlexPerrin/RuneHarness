---
slug: h-mobile-mcp-checkout-stale
track: harness
priority: P2
---
# the mobile devtools MCP runs the main checkout's tools/devtools-mcp.sh, which never receives landed client tips



## alert 113 fault 571 (×2, first 2026-12-16T03:58:56+00:00)
the MCP osrs-devtools-mobile runs ~/osrs-plugins-reverse/tools/devtools-mcp.sh from the main checkout, 15 commits behind origin/main without f72d9ad (client-devtools-bridge-linux-adb, done): every mobile call answers no reply from the client bridge
