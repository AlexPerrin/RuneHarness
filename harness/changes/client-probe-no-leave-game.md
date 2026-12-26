---
slug: client-probe-no-leave-game
track: client
priority: P2
goal: client-api
deps:
- client-port-243
---
# the api-probe leaves the game mid-run (Client.setGameState, openWorldHopper, hopToWorld) and never writes api-probe.tsv

Observed 2026-12-25 in measure client-api f9b3abcc on the desktop fallback (state/client-api/desktop1.log): the probe's last lines are Client.setGameState, Client.openWorldHopper, Client.hopToWorld (11:14:47-48); the client hops (logout, login), then logs out at 11:16:47 and sits in gameState LOADING; the probe writes no report. Calls that change the session (game state, world hop, logout) must not be invoked live by the probe: probe them without the side effect (as client-probe-no-stop did for stopping calls), so the probe finishes and writes its report. Evidence: evidence/h-measure-probe-wait-ends-on-logout/stuck-job.md. With h-measure-probe-wait-ends-on-logout the measure now ends naming the logout instead of hanging.
