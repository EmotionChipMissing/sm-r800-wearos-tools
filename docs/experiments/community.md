# Community changes and performance trials

[Experiment index](README.md) · [Battery comparison](sleep-and-current.md) · [Earlier Bluetooth and Wi-Fi notes](../radio-findings.md)

These are observations from **one SM-R800** using selected changes from four upstream proposals. The commit prefixes identify the versions examined. The local trial retained the existing AOD and SICD modifications. The bezel, palm, calibration and performance options were saved on this watch. These options are specific to the local trial and are **not included in the existing public boot downloads**.

## Wi-Fi power management · [PR #18](https://github.com/Depth118/galaxy-watch-wearos/pull/18) · `f90d053e`

The watch recorded **106 failed scheduled scans in 106 tries**, including retries about **2.096 s** apart. This makes the disconnected scanning path worth investigating. The problem cannot explain a run with radio power verified off.

We compiled the proposed change offline and exercised its scheduling code with simulated connection states on Linux and on the watch. The tests covered timing, busy states, failures, network limits and cancellation. With a request artificially left active while connected, 120 callbacks produced zero scans but still requested 120 wakes. Android may cancel the request on connection.

For the simulated disconnected case the harness requested two real ordinary Android scans, 30 s apart. Both found the known network. Android's single-scan count increased from four to six and the actual connection remained up. **The working driver stayed installed.** We did not deploy the candidate kernel. Real screen-off reconnection, thermal behavior, display protection, wireless recovery and battery impact remain unverified. A build retaining the firmware paths cannot establish recovery safety.

## Performance · [PR #19](https://github.com/Depth118/galaxy-watch-wearos/pull/19) · `36bdaeaa`

The local startup trial raised the minimum online CPU count from one to two, changed swap read-ahead (`page-cluster`) from 3 to 0 and reduced ART heap start/max-free values from 8/8 to 4/2 MiB. All four settings were verified after boot. Kernel debug reductions were compiled offline only.

We used the same local control app and Android's cold-process launch timer. The app did not toggle SICD. A cold process may still use cached files.

| Session | Launches | Median |
|---|---:|---:|
| Previous boot | 4 | 614 ms |
| About two minutes after trial boot | 4 | 1,824.5 ms |
| About six minutes after trial boot | 4 | 472.5 ms |
| After 20 minutes, first batch | 4 | 631.5 ms |
| After 20 minutes, second batch | 4 | 562 ms |
| Both later batches combined | 8 | 588.5 ms |

The later combined median was 4.2% lower than baseline, with the two batches on opposite sides of baseline. Swap-ins varied from 5,782 to 854 pages across those batches versus 3,482 previously. Two complete 16-swipe tests reached every expected screen. Android flagged 100/424 and 151/427 new System UI frames as janky. A first attempt lacked focus and stopped before the swipes. There was no matched earlier frame count. These data cannot support a general speed or smoothness claim.

**CPU minimum follow-up.** With the minimum lowered to one, both cores stayed online in all 104 observations. Three 55 s dark windows at 7–10 minutes after boot averaged 53.85, 53.31 and 54.38 mA, compared with 41.92 mA at 73 minutes under the two-core minimum. Wi-Fi was connected. Different startup activity and time since boot prevent attributing the difference to the setting. The two-core preference was restored.

## Bezel, palm and focus · [PR #20](https://github.com/Depth118/galaxy-watch-wearos/pull/20) · `2bf4b9a5`

The standalone helper kept the [existing Pixel-style physical buttons](../../button-mapping/README.md) and doubled rotary scaling in software. The wearer confirmed list scrolling, palm sleep and one-click Tile navigation in both directions after we corrected face detection. Initial list movement had been about half an item. Exact movement still depends on the app.

On a fresh boot, early turns sometimes opened Quick Settings. Wear OS can report `MODE_WATCH_FACE` while `ChargingActivity` is in front. Focus detection can also time out. Press Home once and wait for the actual face before rotating. A follow-up detector checked both signals in parallel, retried an unknown screen once and ignored ambiguous turns. It passed simulation and inspection on the charging screen, watch face and an app. It has not driven the physical bezel.

## Factory calibration · [PR #22](https://github.com/Depth118/galaxy-watch-wearos/pull/22) · `79e74209`

The trial read the local factory gyro, pressure and heart-rate records from a private, read-only CSA mount with journal replay disabled. The logs showed the three requests reaching Samsung SSP. The mount was removed and the factory partition was never written. Calibration data belongs to the individual device. No factory records are distributed here.

After discarding startup samples, an eight-second check recorded 171 valid gyro events with angular-speed RMS of 0.014315 rad/s and 34 valid pressure events spanning 0.0916 hPa. No reference instrument was available. Heart-rate accuracy was untested. The running kernel reported LSM6DSO, LPS22H and PPS960. Android retained older LSM6DSL and LPS25H labels because the sensor HAL was left in place.

Wear Health Services crashed once while stopping passive tracking in the Pixel context-hub provider. This build did not expose Android's context-hub service. Earlier crashes were also recorded, without comparable traces. The calibration requests alone cannot establish that tracking works.

## Android idle and watch-face compilation

**Light Doze.** With the screen, AOD and radios off, the recorder took 42 samples in the final 200 s of each phase without a wake alarm or wake lock. Android entered light idle about 235 s after the request and remained there about 206 s. Full system suspension stayed at zero.

| Phase | Mean discharge | Median | CPU busy |
|---|---:|---:|---:|
| Original policy | 47.62 mA | 48 mA | 3.53% |
| Light Doze | 47.83 mA | 46 mA | 2.84% |
| Original restored | 44.17 mA | 43 mA | 1.76% |

No convincing reduction emerged. The [separate suspend experiment](sleep-and-current.md) explains why Android idle can coexist with a kernel wake lock.

**Big Time watch face.** We changed only the face's ART compiler filter from `verify` to `speed` and back. Six simulated button wake cycles per phase gave the following medians.

| Filter | Android screen-on timer | First face buffer | Janky frames |
|---|---:|---:|---:|
| Original | 303 ms | 302 ms | 0/46 |
| Speed | 326.5 ms | 334 ms | 0/42 |
| Restored | 306 ms | 328 ms | 0/47 |

The existing face process stayed alive, so use of the newly compiled code was uncertain. A separate class loader took 16.40, 16.88 and 16.43 ms respectively, with a shared-library context mismatch in the speed run. That loader did not render the face. The trial excluded wrist detection and physical panel response. There was no demonstrated benefit from retaining the larger compiled file.

## Real-world battery history

Before the two-core change, one continuous discharge went from 99% to 5% over 14 h 36 min. BatteryStats attributed about 14 h 21 min to `r800helper`, roughly the entire screen-off time, despite hours of Android idling. In four three-hour windows with Wi-Fi off, the period with 176.3 minutes of AOD lost 6.00 percentage points per hour. Three AOD-off windows lost 4.33, 5.67 and 6.67 points per hour. Bluetooth, notifications, motion and battery level varied. These observations show substantial drain with the screen off. They cannot isolate AOD's incremental cost.

[Hardware findings](hardware.md) · [Background work](background-work.md) · [Index](README.md)
