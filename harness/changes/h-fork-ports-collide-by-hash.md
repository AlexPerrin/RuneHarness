---
slug: h-fork-ports-collide-by-hash
track: harness
priority: P2
---
# Two changes can hash to the same ports, so one cannot be up while the other is

tracks/fork/track.sh port() derives a change's ports from a hash of its slug: fork-hotkey-settings-ops and server-friends-chat-clan-channels both get 22484/22485, and the second up fails on 'port is already allocated'; run 798 waited for run 804's down. Done when up takes a free pair (never another instance's), records it for every later command of that instance, with a test.

## alert 144 fault 798 (×1, first 2026-12-26T00:41:24+00:00)
tracks/fork/track.sh port(): fork-hotkey-settings-ops and server-friends-chat-clan-channels hash to the same ports 22484/22485, so an up of one fails (docker: port is already allocated) while the other is up; port() should pick the next free pair and keep it in up.json. Run 798 waits for the other's down (docker wait).
