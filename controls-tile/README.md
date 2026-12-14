# Controls Tile

Download the signed APK from the [release downloads](https://github.com/EmotionChipMissing/sm-r800-wearos-tools/releases/tag/v0.2.0). The APK includes AndroidX Wear Tiles and AndroidX Annotation from the AndroidX project, and ListenableFuture from the Guava project. These dependencies use the [Apache License 2.0](../licenses/Apache-2.0.txt).

The launcher app and Wear OS Tile share seven controls.

- **AOD** toggles the native always-on display setting.
- **Wi-Fi** opens the system Wi-Fi page.
- **Bluetooth** toggles the watch adapter.
- **Volume** opens the system Sound page.
- **Location** toggles the system location setting.
- **ADB debug** toggles ADB debugging.
- **Dev options** opens the system Developer options page, where the Wireless debugging switch and port are shown.

A tap refreshes the displayed state immediately and once after the system has had time to apply the change. The utility uses the Android 11 legacy Bluetooth API and has no internet permission or background polling. Changing a radio can interrupt a connection using that radio.

Build on Windows from the repository root with the SDK and JDK listed in the [main README](../README.md). The build fetches the AndroidX Tile dependencies and checks their pinned SHA‑256 hashes.

```powershell
python .\controls-tile\build.py
adb -s WATCH_SERIAL install -r .\controls-tile\build\WatchControls.apk
adb -s WATCH_SERIAL shell pm grant io.github.emotionchipmissing.r800.controls android.permission.WRITE_SECURE_SETTINGS
```

Replace `WATCH_SERIAL` with the watch’s entry in `adb devices`. The development permission enables the AOD, Location, and ADB controls. To add the Tile, swipe sideways to an existing Tile, hold it, then tap **+ → Controls**. The launcher entry is **Watch controls**.
