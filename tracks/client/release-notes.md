# osrs-runelite {tag}

The official Old School RuneScape Android app, build {build}, with a host for RuneLite's plugins in it. It plays on a private test server that
runs [OpenRune](https://github.com/OpenRune/OpenRune-Server), and cannot sign in to the official game.

## What it needs
- An arm64 Android device or emulator, Android 8.0 or later, and `adb`. The official app is signed differently, so uninstall it first.
- An OpenRune server of game revision {revision} with the Android codecs, as [our fork](https://github.com/AlexPerrin/OpenRune-Server) has them.
- That server's ports on the device's own loopback, by `adb reverse`: 43594 (the game), 8443 (its `jav_config.ws` and the sign-in) and
  the HTTPS port its `jav_config.ws` names.
- That server must hold the login key this APK was built with: the project's own test server. For another server, build the app with its key,
  as the README says.
- The plugins you want, as jars. A new install starts none: the app loads each jar in `/sdcard/Android/data/com.jagex.oldscape.android/files/plugins/`
  when it starts. The repository's `tools/dex-plugin.sh` makes one of a core plugin (`--core <package>`) or of a Plugin Hub plugin's jar;
  `adb push` it there, and `chmod 777` the folder if `adb shell` made it.

## Changes since {last}
{changes}

## Files
- `osrs-runelite-{tag}.apk`: the app to install. It holds Jagex's app content, which our licence does not cover.
- `THIRD_PARTY_NOTICES.md`: the licences of the third-party code in it.
- `offsets.md`, `android-protocol.md`: the offsets and the protocol of build {build}.

Not affiliated with Jagex or RuneLite.
