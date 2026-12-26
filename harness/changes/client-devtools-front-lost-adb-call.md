---
slug: client-devtools-front-lost-adb-call
track: client
priority: P2
---
# A devtools front call hangs when its adb call is lost before the mobile

The front (tools/devtools_mcp.py, run from origin/main by the harness's mcp/landed.py) hung on --call get_client_state until its caller gave up at 90 s, twice in client-mobile-worldmap-close-walks (harness evidence/client-mobile-worldmap-close-walks: after-2-hung-call.txt; merged-17cd7fd-hung-call.txt, run 822, 2026-12-25 20:37:42 ET). Run 822 reports that the mobile's adbd received no request and that adb neither failed nor exited. Refiled from h-devtools-front-adb-hang (fault 822, alert 148) by its answer 66: the fix is in this repo.

Known: with ADB, ANDROID_SDK and ANDROID_HOME unset, _find_adb picks ~/Android/Sdk/platform-tools/adb, the Linux adb, before the Windows adb.exe. Run 829 read run 822's adbd log: the front's requests carry TERM=tmux-256color, which adb.exe calls lack. So the call was most likely not lost in WSL interop, as the fault said, but on the Linux adb's path: its TCP connection over mirrored loopback to the Windows adb server on 5037, or beyond it. Not established: the hop where the call was lost.

In the code: _raw runs `adb shell -T nc` with timeout=180, a timer on the whole call; _from_logcat runs `adb logcat -d` with no bound; post() sends the request again on any status 0 (no HTTP reply), without knowing whether the first one reached the mobile, so an acting tool can act twice.

Done when the front ends a lost adb call on an observed fact (not a timer on the whole call) and runs it again, only if it is observed not to have reached the mobile, or fails naming it, with a test. The criteria cause, lost-call, observed-fact, no-double-act and own-test are carried over from h-devtools-front-adb-hang.
