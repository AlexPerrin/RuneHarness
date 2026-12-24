---
slug: fork-live-desktop-revision-state
track: harness
priority: P2
---
# fork track.sh live-desktop reads the revision from the slug's state/game.yml, not state/live/game.yml, and fails 'no revision'



## alert 83 fault 420 (×1, first 2026-11-09T22:54:30+00:00)
tracks/fork/track.sh live-desktop fails 'no revision: in state/<slug>/game.yml': live_desktop's rev=$(revision) reads $state/game.yml (the slug's), not state/live/game.yml as its comment says (since 04e3776)
