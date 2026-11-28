# SM-R800 Wear OS tools and field notes

Community utilities and troubleshooting notes for the **2018 Samsung Galaxy Watch 46 mm Bluetooth, SM-R800**, running Depth118’s Wear OS 3.5 v1.0 port. The tests documented here used the `#102` kernel and the Android 11 donor build `RWDC.230905.003`. [Upstream release](https://github.com/Depth118/galaxy-watch-wearos/releases/tag/v1.0)

| Project | What it does | Verification |
| --- | --- | --- |
| [Controls Tile](controls-tile/README.md) | Quick access to always-on display, Bluetooth, location, Wi-Fi settings, sound, and debugging | Original utility used on the watch |
| [Vibration settings overlay](vibration-overlay/README.md) | Adds the missing preference that makes the legacy Vibration page crash | Original overlay confirmed on the watch |
| [Button mapping](button-mapping/README.md) | Maps the upper button to Recents and the lower button to Home and Power | Original helper tested on the watch |
| [Bluetooth and Wi-Fi findings](docs/radio-findings.md) | Documents the controller errors, restart loop, and Wi-Fi recovery | Captured from an SM-R800 paired to a Poco X3 Pro |

Use JDK 17, Python 3.11 or newer, and Android SDK Platform 30 and Build Tools 35.0.0 for the Windows APK builds. Set `ANDROID_SDK_ROOT` to the SDK directory and `JAVA_HOME` to your JDK directory. Each build generates a local signing key under its ignored `build` directory. The published APK package names use the `io.github.emotionchipmissing.r800` namespace.

The Bluetooth controller failure is tracked in [Depth118’s issue #12](https://github.com/Depth118/galaxy-watch-wearos/issues/12). The [radio notes](docs/radio-findings.md) describe the observed failures, normal Wi-Fi behavior, and what evidence to collect.
