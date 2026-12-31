# osrs-runelite 243.3-v1

The official Old School RuneScape Android app, build 243.3, with RuneLite's plugins in it. It plays on a private test server that
runs [OpenRune](https://github.com/OpenRune/OpenRune-Server), and cannot sign in to the official game.

## What it needs
- An arm64 Android device or emulator, Android 8.0 or later, and `adb`. The official app is signed differently, so uninstall it first.
- An OpenRune server of game revision 243 with the Android codecs, as [our fork](https://github.com/AlexPerrin/OpenRune-Server) has them.
- That server's ports on the device's own loopback, by `adb reverse`: 43594 (the game), 8443 (its `jav_config.ws` and the sign-in) and
  the HTTPS port its `jav_config.ws` names.
- That server must hold the login key this APK was built with: the project's own test server. For another server, build the app with its key,
  as the README says.

## Changes since v0.1.2
**The game**
- The official app is build 243.3 (v0.1.2 had 241.4), so the server must be of game revision 243.
- A sign-in or a world load no longer aborts the app when two of its web requests end at the same moment.
- Closing the world map, or tapping anything else that covers the minimap, no longer walks your character.
- A mouse wheel notch no longer leaves a pointer behind that takes what you tap next in the scene.

**Plugins**
- World Hopper starts and lists the worlds. They are the official game's, so do not hop from it; it pings none.
- Quest Helper no longer throws at the first sign-in after an install.
- 1211 of the 1252 methods of the RuneLite API pass when called in the running app. New since v0.1.2: the game's models, the scene's terrain and tiles, actors'
  animations and graphics, the cache's configs, projectiles, sounds, interface listeners and world switching, read from and written to the game itself.
- An actor's or NPC's world location is the server's tile, as on desktop, and no longer the drawn position.
- `GraphicChanged` is posted when an actor's graphic changes, and `Client.getRevision()` is 243.
- The devtools plugin's actions reach what they name, whatever is drawn over it, and say so when they were not done.

**Privacy**
- Braze, OneTrust and Firebase Messaging are switched off too, as the app's other telemetry was. Ten patches in all; the build refuses an APK that lacks one.
- A build for release is refused when it is debuggable or carries a private key or personal data.

## Files
- `osrs-runelite-243.3-v1.apk`: the app to install. It holds Jagex's app content, which our licence does not cover.
- `THIRD_PARTY_NOTICES.md`: the licences of the third-party code in it.
- `offsets.md`, `android-protocol.md`: the offsets and the protocol of build 243.3.

Not affiliated with Jagex or RuneLite.
