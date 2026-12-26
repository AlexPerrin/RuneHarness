---
slug: local-world-settings-clan-state
track: fork
priority: P2
deps:
- server-clan-channels
---
# local/world-settings: no clan varbits once clans are on staging

The pin's LoginScript.engineLogin sets varbit.clan_affinitystatus and clan_guest_affinitystatus to 1 at login, for the time the server had no clans. With server-clan-channels merged the server writes both itself at the sixth tick; the pin's line still sends them 0 to 1 at the first tick (evidence/server-clan-channels/in-game.md, run 800), which no recording does (2895, 3084, 3086: 0 until t6). Done when: the pin no longer sets the two varbits and its line in docs/ARCHITECTURE.md (the clan tabs' no-clan state) is gone, after server-clan-channels is on staging.
