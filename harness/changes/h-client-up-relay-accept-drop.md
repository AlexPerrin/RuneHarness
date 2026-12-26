---
slug: h-client-up-relay-accept-drop
track: harness
priority: P2
---
# A dropped WSL interop accept on the DNS relay start fails the whole client up

Run 763: client track up: UtilAcceptVsock accept4 failed 110 on the powershell.exe that starts the DNS relay fails up with 'the DNS relay did not bind 127.0.0.5:53', though the relay printed listening. adb calls already retry this drop; the relay start does not. Done when the relay start survives a dropped interop accept (retry or bind observed directly), with a test.

## alert 137 fault 763 (×1, first 2026-12-25T22:27:25+00:00)
client track up: a dropped WSL interop accept (UtilAcceptVsock accept4 failed 110) on the powershell.exe that starts the DNS relay fails the whole up ('the DNS relay did not bind 127.0.0.5:53', though it printed listening); adb calls retry this, the relay start does not
