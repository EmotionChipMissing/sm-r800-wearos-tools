# Lower polling overhead on the SM-R800

[Field results](../docs/experiments/standby.md) · [Earlier hardware tests](../docs/experiments/hardware.md) · [Upstream source](https://github.com/Depth118/galaxy-watch-wearos/tree/0f865fa6adf01f85d8a5d18ccb8748441c0bb317/payload)

**Install without building** using the [Power Helpers v0.4.0 prerelease](https://github.com/EmotionChipMissing/sm-r800-wearos-tools/releases/tag/v0.4.0). Follow the [compatibility, installation and rollback guide](kit/README.md) and use the complete ZIP. The first two changes ran on a modified 46 mm Bluetooth watch. The public installer and boot images were tested offline only. The optional third patch is a separate prototype and is excluded from installation.

**For port developers** — the startup wrapper checks file hashes. Replacing a file directly on another installation could break startup or recovery. The [builder](kit/build.py) produces matched wrapper, payload and rollback sets for each supported profile.

| Patch | Evidence | Trade-off |
|---|---|---|
| [Dock rotation](dock-rotation.patch) | Running on one watch. Stationary, screen-off sensor interrupts fell from 4.47 to 0.31 per second. Rotation returned to upright on removal. | Turning the watch while docked can take about 16 seconds to register. Two docked orientations were tested in simulation only. |
| [Display watchdog](quiet-watchdog.patch) | The changed polling loop ran across restarts. Settled watchdog CPU time fell from about 2.3% to 0.24% of one core in short samples. | The three-second frame check remains active. A genuine compositor stall was never induced. Recovery on a real fault is unverified. |
| [Optional interrupt counter](counter-prototype.patch) | Counter functions only. Over 48 reads, the original used 31 CPU ticks and the direct reader used 3. A mismatched interrupt selected the fallback. | Depends on the watchdog patch. The full prototype has never been used as the system watchdog. Leave it out of a baseline build. |

The first two changes are independent. The tests measured sensor traffic and CPU work. Neither proves a battery-life gain. No patch here changes the kernel, Wi-Fi driver, emergency downloader, radio firmware, battery calibration or power rails.

## Review on a PC

Use Python 3.11 or newer, Git and optionally a POSIX shell. From the root of this tools repository, with a separate [Depth118 checkout](https://github.com/Depth118/galaxy-watch-wearos) containing commit `0f865fa6adf01f85d8a5d18ccb8748441c0bb317`, run

```sh
python power-helpers/check.py ../galaxy-watch-wearos
```

[The verifier](check.py) reads two pinned Git objects and works in a temporary directory. It applies the patches in table order, compares SHA-256 digests, runs `sh -n` if available, reverses in the opposite order and checks both original hashes. It never runs the watch helpers or contacts a device. On Windows, pass `--shell "C:/Program Files/Git/usr/bin/sh.exe"` if necessary.

To inspect the two independent changes in a **clean, disposable checkout** of the pinned upstream revision, use LF line endings and run these commands from that checkout with the tools repository alongside it.

```sh
git apply --check ../sm-r800-wearos-tools/power-helpers/dock-rotation.patch
git apply --check ../sm-r800-wearos-tools/power-helpers/quiet-watchdog.patch
git apply ../sm-r800-wearos-tools/power-helpers/dock-rotation.patch
git apply ../sm-r800-wearos-tools/power-helpers/quiet-watchdog.patch
git diff -- payload/dockrot.sh payload/android-helper.sh
```

For source rollback use `git apply -R` with the same patch paths. Reverse the optional counter first if it was applied. The reversal check covers the source files only. It cannot verify a watch's boot or wireless recovery. The optional startup selector on our test device is specific to its build.

## What to check when porting

- Rotation uses two agreeing samples, then skips fourteen polling iterations. It rechecks charger presence after a sensor read to avoid applying a stale rotation. Test removal during a sample, an invalid orientation and a stable dock.
- The watchdog still samples frames every three seconds. A missing, empty, malformed or stale error timestamp skips the expensive process lookup. A qualifying error must still pass the original frame, age and cooldown checks. Review the error producer too. It must supply a newline-terminated integer timestamp in seconds.
- The counter prototype checks IRQ 91 and its action name before reading the CPU 0 count. A change in that mapping should select the original interrupt lookup. This is specific to the measured board and helper. Do not assume the same IRQ layout across watches.

The patches include context from the [upstream MIT-licensed project](LICENSE.upstream). The tools and changes here use the [repository license](../LICENSE).
