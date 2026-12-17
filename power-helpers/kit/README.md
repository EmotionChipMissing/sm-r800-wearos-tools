# Power Helpers v0.4.0 for the SM-R800

[Download the complete ZIP](https://github.com/EmotionChipMissing/sm-r800-wearos-tools/releases/download/v0.4.0/SM-R800-v1.0-Power-Helpers-v0.4.0.zip) · [Release and checksum](https://github.com/EmotionChipMissing/sm-r800-wearos-tools/releases/tag/v0.4.0) · [Measurements and source patches](https://github.com/EmotionChipMissing/sm-r800-wearos-tools/tree/v0.4.0/power-helpers)

**Experimental.** Only for the original 46 mm Bluetooth **SM-R800** already running [Depth118 Wear OS v1.0](https://github.com/Depth118/galaxy-watch-wearos/releases/tag/v1.0). Both helper changes ran on one modified watch. The three release images and installer were tested offline only. A boot write can leave the watch unable to start or enter wireless recovery. Back up your data and verify that Download (Wireless) works before staging. If you have no way to recover from failed wireless download, consider waiting for hardware reports.

The display watchdog still checks for frames every three seconds. It skips expensive process checks unless the display error timestamp warrants them. The rotation helper checks the charger every three seconds when undocked. On the dock, it confirms the orientation twice, then samples about every 15 seconds while steady. It checks for removal every second while docked. A turn on the charger may take about 16 seconds to register. Recovery from an actual display stall remains untested. The measurements show lower CPU and sensor activity. Battery runtime improvement remains unknown.

## Choose a supported starting point

| Preflight result | Required installation | Included boot rollback |
| --- | --- | --- |
| `stock` | Unmodified Depth118 Wear OS v1.0 | Original port boot |
| `aod` | This repository's v0.2.0 Combined AOD, already kept and active | Combined AOD boot |
| `sicd` | This repository's v0.3.0 SICD Control with its Combined AOD and SICD helpers kept and active | SICD Control boot |

Stop if your starting point is unknown or differs from preflight. The checks use the running kernel ID, board, framework, startup files, helper hashes and markers. They cannot read back every byte of the installed boot image. Custom images can share an ID. **Do not use on Tizen, LTE models, SM-R810, other ports, brightness-only builds, custom startup configurations or pending trials.** Restore a supported starting point first. Keep your existing AOD and SICD files in place. Do not mix installers.

## Prepare on the computer

1. Download the ZIP and the external `SHA256SUMS.txt` from the release. Use `Get-FileHash .\SM-R800-v1.0-Power-Helpers-v0.4.0.zip -Algorithm SHA256` in PowerShell, or `shasum -a 256 SM-R800-v1.0-Power-Helpers-v0.4.0.zip` on macOS/Linux. Compare the full value before extracting. Keep the external file separate from the internal manifest.
2. Extract into a fresh writable folder for **one watch**. Use Python 3.11+ and [Android Platform Tools](https://developer.android.com/tools/releases/platform-tools) with `adb` on PATH. No compiler, original ROM ZIP, pip packages or maintenance shell are required. Open a terminal in the folder containing `power.py`. Use `python3` or `py -3` in place of `python` if needed. Run `python power.py check`. Stop on any error.
3. Put the watch on a reliable dock at 50% or above. Leave it charging through the write. Keep the PC awake. In Wear OS on a trusted network enable **ADB debugging** and **Wireless debugging**. If needed, pair with `adb pair IP:PAIR_PORT` using the pairing screen and enter the code privately. Then use `adb connect IP:DEBUG_PORT` with the main Wireless debugging address. Approve only your PC. If Wi-Fi sleeps, leave Wi-Fi settings open or temporarily turn Bluetooth off.

## Install for one boot

1. Run the read-only check, replacing `WATCH_SERIAL` with the watch's exact entry in `adb devices`.

   ```sh
   adb devices
   python power.py preflight --serial WATCH_SERIAL
   ```

   Write down the original profile name (`stock`, `aod` or `sicd`) for recovery. Replace `PROFILE` below with that word. Confirm the result matches the setup you actually installed.

2. Stage three verified scripts over ADB and arm the trial.

   ```sh
   python power.py stage --serial WATCH_SERIAL --profile PROFILE
   ```

   Wait for **Trial staged**. Keep this folder. Its local receipt records the profile and image hash only. It cannot identify the physical watch in Download mode. Never switch watches or flash after a failed stage. If interrupted, use `status` and the cleanup steps below before retrying.

3. Follow the [port's instructions](https://github.com/Depth118/galaxy-watch-wearos#install) to select **Download (Wireless)** in the reboot menu. Double-press the bottom button to enter AP mode. Confirm the watch shows **SM-R800**. On the PC run

   ```sh
   python power.py flash --profile PROFILE
   ```

   Type the exact confirmation shown. When the listener starts, join **that watch's SM-R800 Wi-Fi** from the PC within 45 seconds. Stay connected even without internet. Avoid automatic network switching. The tool checks the live partition table before sending a single `dzImage` to boot partition 11. Never run the support scripts or flash an archive separately. **Do not interrupt a write.** If the listener times out before a connection, rerun the same command and rejoin. If a transfer started and failed, check the download screen before attempting recovery.

4. After the reboot, check the face, touch and Wi-Fi, then reconnect ADB on the private network. Update `WATCH_SERIAL` if its port changed. Before another restart run

   ```sh
   python power.py status --serial WATCH_SERIAL
   ```

   Expect **power helpers: active** and **Markers: used**. Check wake and sleep, rotate the docked watch and allow time for rotation, then undock and check that it returns upright. Confirm existing AOD or Bluetooth controls if applicable. If anything is wrong, skip `keep`.

5. **Optional** — only after the above checks pass, run `python power.py keep --serial WATCH_SERIAL`. Restart normally and verify `active` and `keep` using `status`. Otherwise the next normal restart defaults to your previous helpers after the trial has been consumed. The new boot wrapper remains installed until a boot rollback. Turn debugging off when finished.

## Disable or recover

- **Working Wear OS** — run `python power.py disable --serial WATCH_SERIAL` if markers are present. Restart normally. Verify `inactive` and `none` with `status`, then use `python power.py clean --serial WATCH_SERIAL` to remove the staged scripts. This leaves an inactive wrapper. The installer does not overwrite the original helper files.
- **Restore your original boot image** — use the recorded original profile only. Use the same dock, battery, Download (Wireless) AP and PC connection procedure as step 3. Substitute the following command. This path works without ADB or a local stage receipt as long as wireless download still works.

  ```sh
  python power.py rollback --profile PROFILE
  ```

  After a successful rollback, reconnect ADB and remove any remaining markers and scripts as above before a future install. Restoring boot leaves staged files and user data in place. It cannot restore deleted AOD or SICD dependencies. If wireless download is unavailable, stop. Do not guess a profile, bypass verification or try a different model's image.

## What changes

Only the initial startup archive and its length differ from the matching public boot image. The wrapper consumes `once` before starting the trial and checks the staged startup hash. It skips the trial in wireless download, off-mode charging and maintenance mode. The verified startup script bind-mounts temporary copies of the helpers over the expected originals in Android. The staging folder is `/oem/r800dev/android/power-helpers-v1`. The two optional profiles retain their own prerequisites. The kit leaves the radio firmware, Wi-Fi driver and power policy alone. It includes no experimental interrupt counter.

For offline validation, run `python test_power.py` from the extracted kit. The tests use simulated devices and transfers. To reproduce the ZIP as a maintainer, use the public [v0.3.0 complete kit](https://github.com/EmotionChipMissing/sm-r800-wearos-tools/releases/tag/v0.3.0), Git and a Depth118 checkout containing [0f865fa6](https://github.com/Depth118/galaxy-watch-wearos/tree/0f865fa6adf01f85d8a5d18ccb8748441c0bb317). From the repository root or the ZIP's `src` directory run

```sh
python power-helpers/kit/build.py PATH_TO_V0.3.0_KIT.zip PATH_TO_DEPTH118_CHECKOUT OUTPUT_DIRECTORY
```

The builder verifies its inputs and checks that every byte outside the initramfs slot and length is unchanged. See `kernel-source/`, `UPSTREAM-LICENSE` and `LICENSE` inside the ZIP for attribution, kernel inputs and license terms.
