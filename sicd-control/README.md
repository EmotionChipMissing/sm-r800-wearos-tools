# SM-R800 Bluetooth crash workaround • SICD Control v0.3.0

**Experimental.** For the **2018 Galaxy Watch 46 mm Bluetooth SM-R800** already running [Depth118 Wear OS 3.5 v1.0](https://github.com/Depth118/galaxy-watch-wearos/releases/tag/v1.0) (Android 11, `RWDC.230905.003`). Start with an unmodified v1.0 installation or the supported v0.2.0 AOD build and original Bluetooth libraries. Other models, LTE, Tizen and other ports are unsupported.

[Download the complete kit](https://github.com/EmotionChipMissing/sm-r800-wearos-tools/releases/download/v0.3.0/SM-R800-v1.0-SICD-Control-Kit.zip) · [Checksums and individual files](https://github.com/EmotionChipMissing/sm-r800-wearos-tools/releases/tag/v0.3.0) · [Test results](https://github.com/EmotionChipMissing/sm-r800-wearos-tools/blob/main/docs/radio-findings.md#sicd-trials-on-15-december-2026) · [Upstream issue #12](https://github.com/Depth118/galaxy-watch-wearos/issues/12)

## Decide whether to try it

On one SM-R800 the Bluetooth controller repeatedly stopped answering, Android's Bluetooth process crashed, and repeated startup attempts sometimes left Bluetooth off. With an Exynos idle state called SICD disabled and a separate Wear OS idle radio override, we saw **zero service crashes** across two enabled intervals of about 5 h 47 min and 9 h 38 min on the same boot. Some phone connections still dropped. The second interval ended with a manual shutdown for diagnostics.

The watch ran the local prototype. The public version uses a new app identifier, signing key and corresponding startup checksums. Its packaging, startup logic and rollback files were tested offline. **The public build still needs an independent hardware test.** Power use may rise. The available measurements cannot isolate the cost of disabling SICD.

Before flashing, check `adb -s WATCH_SERIAL shell dumpsys bluetooth_manager` for crashes and `adb -s WATCH_SERIAL shell dumpsys WearConnectivityService` for radio decisions. If you only see `OFF_USER_ABSENT`, try the [reversible idle policy setting](https://github.com/EmotionChipMissing/sm-r800-wearos-tools/blob/main/docs/radio-findings.md#checking-a-dropout-on-another-sm-r800) first. It can affect Wi-Fi too. The installer leaves that setting alone. Losing the phone's internet connection alone is insufficient evidence of a controller crash.

## Before you start

- **Flashing can leave the watch unable to boot or recover wirelessly.** Back up irreplaceable data. Confirm you can enter Download (Wireless), see the watch's AP and return to normal Wear OS before staging. Keep the extracted rollback files available offline. Stop if your recovery route, power or Wi-Fi is unreliable.
- Use Python 3.11 or newer, [Android Platform Tools](https://developer.android.com/tools/releases/platform-tools) with `adb` on PATH and a PC with Wi-Fi. No compiler, root shell, developer maintenance boot or full firmware ZIP is required.
- Download the kit ZIP and `SHA256SUMS.txt` from the release. Compare the ZIP's SHA-256 with that file before extracting. In PowerShell, run `Get-FileHash .\SM-R800-v1.0-SICD-Control-Kit.zip -Algorithm SHA256`. Keep the external checksum file **outside** the extracted folder.
- Extract into a fresh writable folder for **one watch** and open a terminal there. Use the complete kit. The APK alone saves a preference. The boot image alone lacks the staged files needed to apply it.
- This installs the v0.2.0 Combined AOD clock and panel changes as a dependency, even if you leave AOD off. It leaves the watch's AOD preference alone. It does not install the optional ambient light sampler. The wireless write targets only the normal boot partition. The APK and startup files are staged separately.
- Put the watch on the dock at 50% or above and leave it there through the write. Use a private network. Keep the PC awake. Avoid automatic network switching during the transfer.

## Install

1. **Check the kit and the watch.** While running Wear OS, enable ADB and Wireless debugging and authorize your PC. Pair if needed using the pairing screen's address with `adb pair IP:PAIR_PORT`. Then use `adb connect IP:DEBUG_PORT` with the main debugging screen's address. Replace `WATCH_SERIAL` below with the watch's exact entry from `adb devices`. If Wear OS drops Wi-Fi, keep Wi-Fi settings open or temporarily turn Bluetooth off in Settings.

   ```sh
   python kit.py check
   adb devices
   python kit.py preflight --serial WATCH_SERIAL
   ```

   Preflight is read-only. It checks the device, kernel, framework, startup files, Bluetooth libraries, SICD state and dock power. If it stops, do not bypass the checks.

2. **Stage over ADB.** This installs SICD Control, prepares the clock framework from the watch's own files and verifies the staged files. Leave the switch at its default.

   ```sh
   python kit.py stage --serial WATCH_SERIAL
   ```

   Wait for `Stage verified`. If the connection drops, reconnect to the same watch and repeat preflight and stage. Never flash after a failed stage. The local receipt records the image hash only. Keep the same folder and watch together.

3. **Flash once.** Follow the [port's Download (Wireless) instructions](https://github.com/Depth118/galaxy-watch-wearos#install) and switch to AP mode. Confirm the watch shows **SM-R800**. Run the following command first, then join the watch's **SM-R800** Wi-Fi from the PC within 45 seconds of the listener starting. Stay on that network even though it has no internet.

   ```sh
   python kit.py flash --model SM-R800
   ```

   The bundled upstream driver has a generic SM-R810 example in its banner. This kit only accepts the known SM-R800 partition table and `dzImage` partition 11. **Never use this kit on an SM-R810.** Leave the connection and dock alone through transfer and reboot. If the listener times out before a connection, restart the command and rejoin the AP. If a write started and then failed, check the watch's download state before attempting recovery. Never interrupt an active write.

4. **Verify before the next restart.** Return the PC and watch to your normal network, reconnect ADB and update `WATCH_SERIAL` if the port changed. Check Wi-Fi and the watch face. Run the first command and look for `Clock framework: active` and `SICD helper: active`. Only then run the second.

   ```sh
   python kit.py status --serial WATCH_SERIAL
   python kit.py keep --serial WATCH_SERIAL
   ```

   On a fresh install the clock hook is a one-boot trial until `keep`. A second boot without it falls back to the original startup. An already persistent Combined setup stays persistent. If the trial expired on the new boot image, repeat preflight and stage on the same watch, restart normally and check again. No additional flash is needed for an expired trial on the installed SICD image.

5. **Turn the workaround on.** Open **SICD Control → Disable SICD** on the watch, then restart normally. Let Android finish starting. The app should show **SICD is off**. Verify that `python kit.py status --serial WATCH_SERIAL` reports `SICD: disabled`. Restore Bluetooth in watch Settings if you turned it off. Turn debugging off when finished.

## Undo or recover

- **Restore normal idle behavior without a PC.** Tap **Restore SICD** and restart normally. Check that the app reads **SICD is on**. Clearing the app's data or uninstalling it and rebooting also removes the request. This leaves the AOD changes installed.
- **Bypass the helper.** From a working ADB session run `python kit.py bypass --serial WATCH_SERIAL` and restart. This renames the helper enable marker to `bypassed` and leaves the clock setup in place. The installer refuses to overwrite a manual bypass.
- **Roll back boot.** The following commands need no ADB or staging receipt. Choose **one**, repeat the same dock and Download (Wireless) procedure from step 3 and connect the PC to the SM-R800 AP while the listener is running. Wireless rollback requires working Download (Wireless) mode.

  | Desired boot | Command |
  | --- | --- |
  | Previous v0.2.0 Combined AOD boot with clock support | `python kit.py rollback --model SM-R800 --to combined` |
  | Original Depth118 v1.0 Wear OS boot | `python kit.py rollback --model SM-R800 --to stock` |

  The Combined boot needs enabled clock files for the clock change. For a previous brightness-only setup, use the [v0.2.0 release](https://github.com/EmotionChipMissing/sm-r800-wearos-tools/releases/tag/v0.2.0). Boot rollback leaves the staged files and app in place, with the SICD helper inactive. It does not reinstall Tizen or undo separate Android settings. Remove the app if you no longer want it.

## What runs and how to reproduce

The app requests no Android permissions. It stores a private, empty preference file. After normal Android startup, a verified helper checks the file and writes `0` once to `/sys/power/cpupm/sicd` if requested and initially enabled. No recurring timer, forced wake lock, Wi-Fi driver change or Bluetooth library replacement is involved. Sniff mode remains available. The switch is applied again on each normal boot until you restore the default.

From the extracted kit, `python src/test_kit.py` runs offline archive and guard tests. On Linux with BusyBox and a temporary directory under `/tmp`, supply `--stock-jar PATH_TO_STOCK_SERVICES_JAR --stock-start PATH_TO_UPSTREAM_START_SH` for the staging and startup simulation. Neither test flashes a watch.

To rebuild from the [source tree](https://github.com/EmotionChipMissing/sm-r800-wearos-tools/tree/v0.3.0/sicd-control), use LF line endings and the Windows SDK/JDK setup in `toolchain.py`. From the repository root, run `python sicd-control/build_app.py` to sign locally or place the released APK under `sicd-control/build/` to use the published signature. Place the v0.2.0 AOD Install Kit ZIP, Combined archive and BOOT Rollback archive in one folder. Use an LF checkout of [Depth118's pinned source](https://github.com/Depth118/galaxy-watch-wearos/tree/0f865fa6adf01f85d8a5d18ccb8748441c0bb317) and run the following.

```sh
python sicd-control/assemble.py V020_ASSETS UPSTREAM_CHECKOUT EMPTY_OUTPUT_FOLDER
```

See `kernel-source/` in the kit for the kernel patch, attribution and build notes. The assembler changes the Combined image's embedded startup wrapper and checks the surrounding bytes. The kit distributes framework deltas. It reconstructs the framework locally.

For [reports on issue #12](https://github.com/Depth118/galaxy-watch-wearos/issues/12), include model, build, SICD readback, idle override, time on battery, AOD state, Bluetooth crash count and whether reconnects occurred. Share redacted summaries only. Keep device identifiers, network names and full logs private.
