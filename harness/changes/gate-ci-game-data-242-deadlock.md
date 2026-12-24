---
slug: gate-ci-game-data-242-deadlock
track: harness
priority: P2
---
# gate-ci waits forever for game-data-<k> of a gate tree whose game.example.yml is rev 242 (head merged with upstream main) because seed() only builds the asset from the head's own image, built on staging's rev 241: fork-friend-add-updates-list's gate has sat in gate-ci for 2h13m with no alert


