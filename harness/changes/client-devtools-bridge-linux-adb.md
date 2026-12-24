---
slug: client-devtools-bridge-linux-adb
track: client
priority: P2
---
# The mobile devtools bridge answers through the Linux adb as through the Windows one

tools/devtools_mcp.py (ff568b1) now finds ~/Android/Sdk/platform-tools/adb (Linux) before the Windows adb.exe, but _raw still undoes Windows adb's LF->CRLF on every reply: on Linux adb's plain CRLF it turns the header's \r\n\r\n into \n\n, finds no body, and every osrs-devtools-mobile call ends 'no reply from the client bridge' (run 537, emulator-5560, game LOGGED_IN; the same call with ADB=adb.exe answers). Done when the undo applies only to the Windows adb's output (or one adb is picked), and an osrs-devtools-mobile get_client_state on an up mobile answers with no ADB override.
