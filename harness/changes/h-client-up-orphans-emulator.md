---
slug: h-client-up-orphans-emulator
track: harness
priority: P2
---
# client track.sh up over a live up of the same slug leaves the first emulator running

tracks/client/track.sh up, run while the same slug's recorded emulator is still running (its app died), boots a second emulator and overwrites the record of the first, so down stops only the second. Done when up over a recorded, still-running emulator of the same slug leaves exactly one emulator of that slug (stopped first or reused), and down then leaves none.

## alert 124 fault 655 (×1, first 2026-12-25T16:40:08+00:00)
tracks/client/track.sh up over a live up of the same slug (its app died, emulator still running) boots a second emulator and overwrites state/<slug>/serial and emulator.winpid, so down stops only the new one and the first stays running under the run's scope; up should down (or reuse) the recorded emulator first
