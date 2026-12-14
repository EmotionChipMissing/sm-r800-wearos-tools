# SM-R800 v1.0 AOD installation kit

This kit applies the tested clock and low-power brightness fixes to the **2018 Samsung Galaxy Watch 46 mm Bluetooth, SM-R800**, already running [Depth118’s Wear OS 3.5 v1.0 port](https://github.com/Depth118/galaxy-watch-wearos/releases/tag/v1.0). Use Python 3.11 or newer, Android Platform Tools, an authorized connection to your own watch, and the original `R800-WearOS.zip` from that release. The kit contains prebuilt binary patches and the light-sensor helper. It works without Java, an Android SDK, or a compiler.

The combined boot image uses the tested AOD panel changes and the port’s DECON and UART fixes. The checked stock framework and startup script are required to enable the clock change. This kit is specific to the SM-R800 v1.0 donor image `RWDC.230905.003`.

## Download a ready-to-flash boot file

The [v0.2.0 release](https://github.com/EmotionChipMissing/sm-r800-wearos-tools/releases/tag/v0.2.0) has the tested boot-only archives under **Assets**. Each archive contains one `dzImage` and targets only the Bluetooth SM-R800 on the v1.0 port.

| Archive | Use |
| --- | --- |
| [AOD Brightness](https://github.com/EmotionChipMissing/sm-r800-wearos-tools/releases/download/v0.2.0/SM-R800-v1.0-AOD-Brightness.tar.md5) | Installs the panel brightness fix. The prebuilt sampler starts adaptive changes on demand. |
| [AOD Combined](https://github.com/EmotionChipMissing/sm-r800-wearos-tools/releases/download/v0.2.0/SM-R800-v1.0-AOD-Combined.tar.md5) | Adds the boot hook for the clock fix. Stage the matching framework from your watch before flashing if you want to enable the clock change. |
| [Stock boot rollback](https://github.com/EmotionChipMissing/sm-r800-wearos-tools/releases/download/v0.2.0/SM-R800-v1.0-BOOT-Rollback.tar.md5) | Restores the boot image from the original v1.0 release. |

Use the **AP** slot in your NetOdin setup. Keep the other slots empty and leave repartitioning off. You can also use the verified flash guard in this kit. With a downloaded combined archive, start at the staging step below and give it the path to your downloaded file.

For the brightness-only archive, use the [prebuilt sampler ZIP](https://github.com/EmotionChipMissing/sm-r800-wearos-tools/releases/download/v0.2.0/SM-R800-Adaptive-AOD-Sampler.zip) if you want to start a trial directly with ADB. The ZIP includes the commands to run it.

## Reconstruct the boot files locally

Extract the kit on your computer, open a terminal in its directory, and run:

```powershell
python install.py prepare PATH_TO_R800-WearOS.zip
python flash.py --fetch-driver
```

The output includes the combined AOD fix, a brightness-only boot image, and a stock boot-only rollback archive. The preparer verifies the original release checksum and reconstructs the exact tested archives. The second command downloads and verifies the upstream flasher while you still have internet access. Keep the rollback file with the kit.

## Install the combined clock and brightness fixes

1. While Android is running normally, open **Developer options → Wireless debugging** on the watch. Connect ADB and use the exact watch entry from `adb devices` in place of `WATCH_SERIAL`.
2. Verify compatibility and arm the clock fix for one boot.

   ```powershell
   python install.py stage --serial WATCH_SERIAL --ap output/SM-R800-v1.0-AOD-Combined.tar.md5
   ```

3. Keep the watch on the dock above 50% battery and enter **Download (Wireless)** AP mode. Follow the [port’s download-mode instructions](https://github.com/Depth118/galaxy-watch-wearos#install). Start the guarded flasher and connect your computer’s Wi-Fi to **SM-R800** while it is listening. If the computer joined before the listener started, reconnect it to the watch AP.

   ```powershell
   python flash.py output/SM-R800-v1.0-AOD-Combined.tar.md5
   ```

   The flasher expects the watch at `192.168.49.1` on its download-mode network. It verifies the archive and the live SM-R800 partition table before sending the single boot member `dzImage`. Leave the watch on the dock until it finishes and reboots. NetOdin’s generic banner may say SM-R810. The live partition check determines whether the transfer proceeds.

4. Reconnect ADB in Android. Let the native always-on face dim and check that the minutes advance normally. If the clock works, keep the same fix enabled across reboots.

   ```powershell
   python install.py status --serial WATCH_SERIAL
   python install.py enable --serial WATCH_SERIAL
   ```

   Until enabled, the framework change is active for one boot. To turn the clock change off after enabling it, run `python install.py disable --serial WATCH_SERIAL` and restart. If you need to restore the stock boot, use the same Download (Wireless) AP method with `output/SM-R800-v1.0-BOOT-Rollback.tar.md5`.

## Adaptive brightness test

Turn on AOD and automatic brightness in Settings. After installing either AOD boot image, run:

```powershell
python install.py sampler --serial WATCH_SERIAL --seconds 420
```

Let the face dim and hold a flashlight over the front of the watch for up to two minutes without waking the screen. The helper samples the light sensor during AOD using a non-wakeup alarm. It clears the temporary override when the trial ends. The clock fix persists when enabled, and brightness sampling runs on demand for the requested time.

For brightness alone, use the brightness archive in both the stage and flash steps. Add `--variant brightness` when running `install.py stage`. That mode verifies compatibility and skips staging a modified framework.

[Charging AOD and pixel-shifting notes](https://github.com/EmotionChipMissing/sm-r800-wearos-tools/blob/main/docs/charging-and-power.md)

The flash guard uses the [pinned upstream NetOdin script](https://github.com/Depth118/galaxy-watch-wearos/blob/0f865fa6adf01f85d8a5d18ccb8748441c0bb317/installer/netodin.py), which the kit downloads directly from the port repository. The kernel patches follow the port kernel’s license. This package supplies deltas and reconstructs the donor framework locally from the owner’s watch.
