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
- The official Android client's run orb reaches the test server
- check: every native offset the build uses is inside the function it names
- client-state.md: the app reads its server at 127.0.0.1, and what else the 243.3 release run contradicts
- check: --release passes on an APK that is not debuggable
- World Hopper: the world list fetch and its ping throw on the mobile
- Quest Helper: an exception at the first login of a fresh install
- The app asks for no Braze, OneTrust or Firebase host
- A release is named <OSRS build>-v<n>: no VERSION of our own
- ./check --release refuses an APK that carries a key or personal data
- fix(devtools): use_item plays an item's Use
- A devtools front call hangs when its adb call is lost before the mobile
- api-probe: the measure reaches every set-up-dependent instance by itself, on the slug's own fresh account
- The official Android client sets its hotkeys in the hotkey settings panel on the live test server
- The official Android client's hotkeys reach the live test server
- The app aborts while it loads the world after Play Now
- The official Android client's run, prayer and special attack orbs reach the live test server
- Client.getRevision() is 243 on the 243.3 build, and no source comment names 242.3
- The devtools drag on mobile takes where the same touch drag does
- fix(devtools): pickup_item takes an item that lies on a table
- docs/client-state.md goes, what is still true in it moved to the doc that owns it
- The minimap's Minimise sent right after sign-in does nothing
- fix: the API probe takes the desktop's port with its key
- fix: mobile devtools use_item plays an item on another inventory item
- protmap check-module reports a prot the Android module does not bind as 'falls back to desktop', but RSProt has no such fallback
- fix: devtools wait_for container is met by an item that is already held
- The mobile devtools' walk_to walks to its tile, whatever is drawn over it
- fix: devtools use_item finds a loc whose base has no name
- fix: the API probe stops the desktop it started
- fix: the desktop of an API probe that is killed goes with it
- fix: devtools: wait_for dialogue sees the box of two objects
- fix: devtools wait_for misses what the action before it caused when that came before the wait's call
- fix: devtools interact_object plays the option on the object asked for, not on an npc drawn over it
- fix: devtools wait_for misses what a long desktop walk caused before its last click
- fix: devtools item_action Use selects the item on a mobile
- fix: devtools interact_player plays the option on the player asked for, not on what is drawn over it
- feat: devtools get_widget and get_dialogue say the animation a chathead plays
- fix: GraphicChanged is posted when an actor's graphic changes
- fix: devtools get_script_history keeps what the server sent for the whole window asked
- fix: devtools says an action was not done when its target is off the mobile's screen
- fix: a mouse wheel notch over the scene leaves no pointer behind that takes the host's scene picks

## Files
- `osrs-runelite-243.3-v1.apk`: the app to install. It holds Jagex's app content, which our licence does not cover.
- `THIRD_PARTY_NOTICES.md`: the licences of the third-party code in it.
- `offsets.md`, `android-protocol.md`: the offsets and the protocol of build 243.3.

Not affiliated with Jagex or RuneLite.
