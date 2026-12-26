---
name: qa-client
description: "The client reviewer's aggregate for a release, and the dev's self-check for a client change: device regression, network QA, native claims, the single APK, parity with desktop (A/B). Judges the release rows."
---
# QA, client (judgment; the device bring-up and the probe are scripts)

Facts: `tracks/client/track.sh up <slug>` (emulator, install after the repack-log check, login, devtools port), `log`,
`measure` (the API probe report), the `osrs-devtools-mobile` data tools; `reverse` (client repo skill) for native claims.

## A client change (dev, before hand-over)
- The changed plugin or host path shown working on the device: a data-tool dump or a logcat extract, never a
  screenshot unless the claim is about drawing.
- **A/B** when the change claims parity with desktop: both clients in the same state by the same commands, stepped in
  lockstep; per step the plugin's widgets, varps and highlight targets; a screenshot only for a drawing difference.

## A release (qa)
The device run is not judged: `stack/client_replay.py <server> --release` installs the `./check --release` APK on a device
without the official app, signs in, starts it again after a force-stop, installs it over itself, samples its network and
reads its log, and `hd card` refuses an APK that has not passed. `./check` holds the signature, the alignment, the one ABI, the
notices and the native offsets. Judged, each once:
1. Core and pinned hub plugins shown working where a scenario exists for them.
2. Release notes by `pr-text`'s claims rule.
Emulator quirks that stay judgment: Chrome's local-network grant, the OneTrust dialog, injected events refused
(use `adb shell input`), idle logout at 5 min, the server holding a session after a force-stop.
