# Always-on clock fix for the Galaxy Watch SM-R800

On the 2018 Galaxy Watch 46 mm running Depth118’s Wear OS 3.5 port, the dim watch face could hold a minute and then advance by two. This was reproduced on the stock Big Time face. Android still knew the correct time while the face displayed the previous minute.

The upstream report tracks reproductions and integration discussion. [Depth118’s AOD clock issue #27](https://github.com/Depth118/galaxy-watch-wearos/issues/27)

The Wear OS ambient wakeup and Android’s non-wakeup `TIME_TICK` use the same minute boundary. On the watch, the wakeup sometimes landed one millisecond before the clock tick. Android put that clock tick into its screen-off alarm queue and delivered it at a later wakeup. This patch delays the existing exact, one-shot `ambient` wakeup by 200 ms. It matches the Wear OS ambient package, listener tag, system UID and alarm type. It keeps one ambient wakeup per minute and leaves unrelated alarm scheduling alone. [Android 11 alarm scheduling source](https://android.googlesource.com/platform/frameworks/base/+/refs/heads/android11-release/services/core/java/com/android/server/AlarmManagerService.java)

## What was verified

- The trial boot rendered three consecutive minutes on the dock. Two of those ticks were delivered 200 ms after the boundary.
- A normal restart loaded the patched framework again. Off the dock, a dim watch-face capture showed the correct minute and the next ambient wakeup was scheduled 199 ms after `TIME_TICK`.
- Wi-Fi rejoined the saved network after both boots. The kernel radio driver objects and the checked Wi-Fi firmware and Bluetooth vendor library hashes matched the baseline.
- These checks cover one SM-R800 on Wear OS 3.5 v1.0, donor build `RWDC.230905.003`. They did not measure overnight battery life.

## Build from your own framework

For a build-free install on the matched v1.0 build, use the [release installation kit](../aod-install/README.md).

Use Python, Git, Java, and the `jadx-1.5.7-all.jar` file from the [jadx 1.5.7 release](https://github.com/skylot/jadx/releases/tag/v1.5.7). The builder accepts the exact unmodified `services.jar` checked on the test watch. A framework with a different hash needs its own review. The builder checks the patched DEX against the tested build before creating a local JAR.

```powershell
adb -s WATCH_SERIAL pull /system/framework/services.jar stock-services.jar
python .\aod-clock\build.py stock-services.jar --smali-jar PATH_TO_JADX_JAR --output patched-services.jar
```

## Boot integration used for the test

The output is a framework JAR for port integration. [The boot wrapper](boot-wrapper.sh) and [the startup patch](boot-start.patch) show the verified integration. The startup patch targets the v1.0 startup script with SHA-256 `5fa7320d9ae279c2a60d37f0401a709dceb6fcdba221018f6e9bc305b650b440`. Apply it with `git -c core.autocrlf=false apply PATH_TO_BOOT_START_PATCH` to preserve the Unix line endings used by the wrapper’s hash check.

The trial boot ramdisk contained the wrapper at `/r800-aod-start.sh` and invoked it in place of the usual port startup script. During normal Wear OS operation, the staged files lived in `/oem/r800dev/android/aod-clock-trial/` as `start.sh` and `services.jar`. The wrapper verified their hashes, then the patched startup script bind-mounted the replacement JAR over the stock framework before Android init started. The system image stayed read-only.

The `pending` marker armed the next boot. It was consumed before launching the patched startup, so the following restart returned to the original framework. After testing, the `enabled` marker kept the change active. Removing it and restarting used the original framework again. Keep the known-good boot package for the specific watch. The JAR builder does not install or activate anything on the watch.

The patch modifies the donor’s Android alarm manager. The original framework JAR and donor binaries are supplied by the device owner.
