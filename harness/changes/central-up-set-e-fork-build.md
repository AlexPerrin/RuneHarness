---
slug: central-up-set-e-fork-build
track: harness
priority: P2
---
# central track.sh up exits on a fork build without tokenLogin before the fork up's central_staged merge



## alert 78 fault 387 (×1, first 2026-11-09T17:09:17+00:00)
tracks/central/track.sh up: under set -e the fork build of the head without tokenLogin fails (WorldLinkPacketDsl tokenLogin unresolved) and up exits before the fork up's central_staged merge with Central staging; the brief's 'a head without it is merged with Central's staging first' never runs
