---
slug: fork-android-client-mobile-gameframe
track: fork
priority: P2
deps:
- fork-staging-merges-main-d91e50c8d
---
# The official Android client logs in to the mobile gameframe (601), not the desktop one

Seen by client-port-243 (run 687) on the live revision-243 server (98c867170) with the official Android 243.3 client: it is given the desktop resizable gameframe (161 toplevel_osrs_stretch, orbs, side panels), where the same client track on the revision-242 server was given 601 (toplevel_osm) until 2026-12-24 23:37 (evidence/client-api/api-probe.tsv getTopLevelInterfaceId 601; evidence/client-port-243/api-probe.tsv 161). Cause: c18b73f50 (upstream 'Mobile Ui support') sets ui.clientPlatform from ClientPlatform.fromDeviceName(hostPlatformStats.deviceName) alone (AccountLoadResponseHook.toClientPlatform), which is MOBILE only for the browser client's 'web-mobile:' prefix; the Android client is known by loginBlock.header.clientType (OldSchoolClientType.ANDROID, as NetworkScript sets player.mobileClient) and falls to DESKTOP, so GameframeScript.openLoginGameframe, the orbs (orbs_osm), MobileChatScript, MobileHotkeyScript and the world map's mobile ops all take the desktop path. Repro: tracks/client/track.sh up client-port-243, then devtools list_interfaces: 161. Fix: the platform is MOBILE when the login block's client type is ANDROID (or IOS), the device name deciding only the browser's. Done when the official Android client logs in to 601 with orbs_osm and its side tabs, chat and hotkeys work, and a desktop client still gets its own gameframe.
