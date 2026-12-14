# Vibration settings overlay

The [release downloads](https://github.com/EmotionChipMissing/sm-r800-wearos-tools/releases/tag/v0.2.0) include the prebuilt product overlay and placement instructions.

On the tested v1.0 donor build, the Vibration page crashes because `VibrationSettingsFragment` initializes `pref_silenceWhenNotWorn` while the legacy resource omits the switch. The overlay builder adds that switch to `xml/prefs_vibration_legacy` using the settings package’s existing labels.

Use the SDK and JDK listed in the [main README](../README.md). Supply the Settings and framework resource APKs extracted from your own watch, and decode the Settings APK to obtain its `res/xml/prefs_vibration_legacy.xml`. The builder checks the Settings APK hash against the tested donor image.

```powershell
python .\vibration-overlay\build.py --legacy-xml PATH_TO_LEGACY_XML --framework-apk PATH_TO_FRAMEWORK_RES_APK --settings-apk PATH_TO_CLOCKWORK_SETTINGS_APK
```

Output is `vibration-overlay/build/R800VibrationFix.apk`. It is an Android product overlay designed for the port’s existing preinstalled overlay mechanism. A normal user app installation cannot apply it on this ROM. The original working overlay was placed at `/oem/r800dev/android/overlay/R800VibrationFix/R800VibrationFix.apk`, where the port picks it up at boot.

After the product overlay is present, its state can be changed through the authenticated watch ADB connection. Reopen Settings after applying either command.

```sh
adb -s WATCH_SERIAL shell cmd overlay enable --user 0 io.github.emotionchipmissing.r800.vibrationfix
adb -s WATCH_SERIAL shell cmd overlay disable --user 0 io.github.emotionchipmissing.r800.vibrationfix
```
