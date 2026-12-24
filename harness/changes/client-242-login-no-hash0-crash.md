---
slug: client-242-login-no-hash0-crash
track: client
priority: P1
deps:
- client-api-probe-242
- fork-242-cs2-group-3741-hash0
---
# The official Android 242.3 client stays logged in on the deployed 242 stack once archive 12 has no hash-0 group

Live proof of fork-242-cs2-group-3741-hash0 (its own up has no mobile). Once that change is live: python3 -I evidence/fork-242-cs2-group-3741-hash0/archive12_names.py on the live stack's /app/.data/cache/LIVE exits 0, and tracks/client/track.sh up of the client-api-probe-242 build on the deployed stack reaches LOGGED_IN and stays up past the load of archives 12 and 13 (the earlier SIGSEGV at osclient.so 0x41c530 came ~16 s after login; evidence/client-api-probe-242/crash-242-login.txt): logcat holds no SIGSEGV and the client stays logged in for 2 minutes.
