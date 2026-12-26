---
slug: client-devtools-drag-unlike-touch
track: client
priority: P3
---
# The devtools drag on mobile takes where the same touch drag does

On the official Android client, dragging the Inventory Tab row of hotkey_settings_new (891:29) onto a hotkey slot: the devtools drag of 150 steps of 20 ms (nominal 3 s) set the slot 0 times of 11, and 20 steps of 40 ms most times but not all; adb shell input swipe over the same kind of path in 3000 ms set it 3 of 3, in 800 ms 0 of 3, draganddrop (800 and 1500 ms) 0 of 6. In every miss client and server agree, so the client did not take the gesture. Evidence: harness evidence/client-hotkey-settings-ops-live/live.md, play.txt (DRAG lines), qa857.txt (ADBDRAG lines), drags.py, qa857-adbdrag.py. Slots differ (devtools: slot 3; adb: slot 2).

Not established: what in the injected events (timing, pointer events, coordinates) differs from the emulator's touch.

Done when the cause is named from the events the client receives in both cases, and the devtools drag sets the slot in every one of 10 tries with one documented choice of steps and delay, or its default; the sentence on the drag in docs/client-state.md says what is then true.
