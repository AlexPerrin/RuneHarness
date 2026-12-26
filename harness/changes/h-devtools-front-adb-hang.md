---
slug: h-devtools-front-adb-hang
track: harness
priority: P2
---
# A devtools front call hangs forever when WSL interop loses its adb.exe call

Seen by run 822 (client-mobile-worldmap-close-walks): mcp/devtools_mcp.py --call get_client_state hung 90 s, the mobile's adbd received no request, and the adb.exe call neither failed (no 'accept4 failed') nor exited; seen once before by the same change (after-2-hung-call.txt). h-client-up-relay-accept-drop covers only a drop that reports accept4 in the client track. Done when the front ends a lost adb call on an observed fact (not a timer on the whole call) and runs it again or fails naming it, with a test.

## alert 148 fault 822 (×1, first 2026-12-26T01:42:30+00:00)
devtools_mcp.py --call get_client_state hung 90 s on 2026-12-25 20:37:42 ET: the mobile's adbd received no request, so the adb.exe call was lost through WSL interop without an 'accept4 failed' or an exit; the front has no recovery (seen once before, after-2-hung-call.txt)
