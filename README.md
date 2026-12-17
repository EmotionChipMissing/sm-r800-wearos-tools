# Samsung Galaxy Watch SM-R800 Wear OS mods and fixes

Community utilities and troubleshooting notes for the **2018 Samsung Galaxy Watch 46 mm Bluetooth, SM-R800**, running Depth118’s Wear OS 3.5 v1.0 port. Initial tests used the `#102` kernel and the Android 11 donor build `RWDC.230905.003`. Later field reports describe local modifications. [Upstream release](https://github.com/Depth118/galaxy-watch-wearos/releases/tag/v1.0)

**17 December 2026 · [Power Helpers v0.4.0 prerelease](https://github.com/EmotionChipMissing/sm-r800-wearos-tools/releases/tag/v0.4.0)** bundles the quieter display watchdog and lower-frequency charger rotation checks. [Read the installation and rollback guide](power-helpers/kit/README.md) before downloading. The complete ZIP includes three prebuilt profiles, one-boot trials and matching rollback images. Both changes ran on one modified watch. The new packages have only been tested offline. [Source patches and measurements](power-helpers/README.md)

**[Does deep sleep improve battery life?](docs/experiments/standby.md)** The watch suspended for 99.3% of a three-minute window. Including the busy period after wake reduced the apparent saving to about 4.5 mA, close to the sensitivity of this short comparison. We kept normal standby and the 178 MHz bus setting. [Current chart and measurements](docs/experiments/data/README.md) · [CPU, display and storage checks](docs/experiments/subsystems.md) · [All field results](docs/experiments/README.md)

**Bluetooth crashes or adapter stuck off?** The [v0.3.0 experimental SICD Control kit](https://github.com/EmotionChipMissing/sm-r800-wearos-tools/releases/tag/v0.3.0) includes a reversible switch, the Combined AOD changes and two boot rollback options. Read the [installation and recovery guide](sicd-control/README.md) first. Use the complete ZIP. The APK and boot archive depend on files staged from your watch.

The [v0.2.0 release downloads](https://github.com/EmotionChipMissing/sm-r800-wearos-tools/releases/tag/v0.2.0) include ready-to-flash AOD boot archives and a stock boot rollback, a build-free [AOD installation kit](aod-install/README.md), a signed Controls APK, a vibration overlay package, and the prebuilt button helper.

| Project | What it does | Verification |
| --- | --- | --- |
| [Power Helpers](power-helpers/kit/README.md) | Reduces watchdog process lookups and docked sensor polling | Helpers tested on one watch, public kit tested offline |
| [SICD Control](sicd-control/README.md) | Lets you disable one Exynos idle state after startup to test a Bluetooth crash workaround | Local prototype on one watch, public build tested offline |
| [Controls Tile](controls-tile/README.md) | Quick access to always-on display, Bluetooth, location, Wi-Fi settings, sound, and debugging | Original utility used on the watch |
| [Vibration settings overlay](vibration-overlay/README.md) | Adds the missing preference that makes the legacy Vibration page crash | Original overlay confirmed on the watch |
| [Button mapping](button-mapping/README.md) | Maps the upper button to Recents and the lower button to Home and Power | Original helper tested on the watch |
| [AOD clock](aod-clock/README.md) | Fixes skipped minutes on the dim watch face by retiming the existing ambient wakeup | Verified on and off the dock and after a restart |
| [Adaptive AOD brightness](aod-brightness/README.md) | Applies pending low-power brightness changes on the next display refresh | Brighter dim display observed with a flashlight on the dock |
| [Charging AOD, pixel shifting and power](docs/charging-and-power.md) | Restores charging AOD for the current boot and records pixel shifting and battery-current observations | Charging AOD confirmed and Android offset activity observed |
| [Bluetooth and Wi-Fi findings](docs/radio-findings.md) | Documents the controller errors, restart loop, and Wi-Fi recovery | Captured from an SM-R800 paired to a Poco X3 Pro |

Start with [Depth118’s installation instructions](https://github.com/Depth118/galaxy-watch-wearos#install) if the watch still runs Tizen. These mods target the **SM-R800 Bluetooth model** after the Wear OS port is installed.

Use JDK 17, Python 3.11 or newer, and Android SDK Platform 30 and Build Tools 35.0.0 for the Windows APK builds. Set `ANDROID_SDK_ROOT` to the SDK directory and `JAVA_HOME` to your JDK directory. The APK builds use a local signing key in the ignored `build` directory and the `io.github.emotionchipmissing.r800` package namespace.

**Bluetooth update, 15 December 2026.** One watch recorded zero Bluetooth service crashes across two adapter-on intervals of 5 h 47 min and 9 h 38 min on the same boot. SICD was disabled and a separate idle radio override was active. Phone link interruptions still occurred. The [test results](docs/radio-findings.md#sicd-trials-on-15-december-2026) distinguish service crashes, phone disconnects and Wear OS radio policy. The v0.2.0 AOD downloads leave SICD at its default. Please share comparable results in [Depth118’s issue #12](https://github.com/Depth118/galaxy-watch-wearos/issues/12).
