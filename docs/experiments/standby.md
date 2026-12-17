# What full sleep saved on one Galaxy Watch SM-R800

17 December 2026 · [Experiment index](README.md) · [Source patches](../../power-helpers/README.md) · [Public readings](data/README.md) · [Offline calculator](check.py)

**The watch suspended for 178.729 of 179.971 scheduled seconds. The estimated saving shrank to about 4.5 mA when we included the return to idle.** This is close to the effect of shifting each measurement by one raw gauge step. We kept the normal sleep profile. We have no reliable all-day runtime estimate.

The device was a 2018 46 mm Bluetooth Galaxy Watch running [Depth118’s Wear OS 3.5 port](https://github.com/Depth118/galaxy-watch-wearos), Android 11 build `RWDC.230905.003`, with local changes including an optimized display watchdog. The 178 MHz display bus setting was in effect and SICD was disabled. This build differs from the original port and the previously published boot packages.

## One boot, two idle controls

After startup we cleared the temporary sleep flag while charging. A local recorder waited for the watch to leave the dock with the screen, Wi-Fi, Bluetooth and AOD off. We waited 45 seconds, measured three minutes with a partial CPU wake lock, released it for three minutes, allowed 45 seconds to settle after a single wake timer, then repeated the first idle control. All three windows used the same kernel and power-domain settings. The partial lock approximates the ordinary suspend blocker. We did not keep ADB connected between phases.

![Current readings, with the three intervals and the wake burst shown separately](data/standby.svg)

| Window | Gauge interval | Raw steps lost | Estimated draw | Direct awake readings |
|---|---:|---:|---:|---:|
| Idle before | 170.318 s | 31 | 75.51 mA | Mean 73.77 mA |
| Full sleep allowed | 185.820 s | 29 | 64.74 mA | No continuous samples |
| Wake and settle | 50.095 s | 10 | 82.81 mA | Peak 121 mA |
| Idle after | 170.311 s | 29 | 70.64 mA | Mean 66.39 mA |

The shaded windows follow the [gauge boundaries](data/standby.csv). These differ from the [timer events](data/standby-events.csv) because the battery monitor runs periodically. We used the first and last complete raw readings inside each idle control and the charge lost between the last pre-sleep sample and the reading nearest the return timer after resume. The sleep charge interval includes 6.42 s of ordinary idle before release. It was 96.2% suspended, compared with 99.3% of the scheduled phase. Using the first reading on resume instead gives 64.94 mA.

The memory interface and the monitored imaging, voice-trigger and display/audio domains powered down. The real-time clock woke the watch once. A subsequent brief attempt to re-enter suspend returned `alarmtimer -16` just before the timer callback took the lock again. That error came after the successful sleep. The later physical Home wake falls outside the comparison. Both Wi-Fi interrupt counters stayed flat during the trial.

### Counting the cost of waking

- **During the sleep window**, linear interpolation between the two idle controls predicts 73.4 mA without a change. The difference is about 8.6 mA.
- **After resume**, storage traffic increased by 89.4 MiB in 43.5 s. Current samples reached 121 mA. These counters do not identify which task initiated the work or how much energy storage consumed.
- **Across sleep and recovery**, 39 steps over 235.915 s imply 68.58 mA against an interpolated 73.07 mA. The apparent saving is about 0.29 mAh over that interval. Moving the estimate for each window by one step can shift this comparison by about 4.2 mA. This sensitivity calculation does not give a statistical confidence interval.

The direct readings during the first idle control averaged 69.8, 74.8 and 76.3 mA across successive thirds. The second control went from 68.8 through 66.3 to 64.2 mA. CPU busy time was 2.15% before and 3.07% afterward. Linear drift is a simplifying assumption. A change in the gauge estimate or in background load can overwhelm a small saving.

## Earlier runs and wake sources

| Test on the same watch | Ordinary idle estimate | Sleep estimate | Suspended time in sleep charge interval |
|---|---:|---:|---:|
| [Earlier mid-charge observation](sleep-and-current.md#mid-charge-comparison) | 19.8 mA | 18.0 mA | 321.595 of 322.948 s |
| 35 s settling after darkness | 28.81 mA | 24.92 mA | 325.951 of 332.954 s |
| 270 s settling after darkness | 59.41 mA | 37.54 mA | 1,307.617 of 1,326.019 s |

The two December 17 repeats used a screen-off control before sleep. Their charge levels, time since startup and workloads differed. In the longer run the first nine minutes implied 47.78 mA and the last thirteen 30.35 mA. Across five suspends there was one sensor hub wake followed by four RTC wakes. The hub's wear-state packet arrived about 11 ms after IRQ 109. The off-wrist event ended the first long suspend, after the elevated charge loss had already occurred. We found no repeated sensor-hub wake pattern. An RTC wake alone does not identify a user alarm.

The earlier windows included about 17.50 s awake versus 0.90 s later. Even assigning 250 mA to all awake time in each group gives 41.1 versus 30.1 mA during suspension. This is a hypothetical sensitivity check. We have no independent battery meter.

## Why readings differ from Tizen

- **Wireless receiver.** Samsung's [reference build](https://github.com/UsrBinLuna/kernel_samsung_galileo/blob/f1b680406835a7c011ca91e775cb5e73444475fa/arch/arm64/configs/tizen_galileo_defconfig#L1914-L1915) includes a [P9222 receiver current sensor](https://github.com/UsrBinLuna/kernel_samsung_galileo/blob/f1b680406835a7c011ca91e775cb5e73444475fa/drivers/battery_v2/p9222_charger.c#L1739-L1746). Its [diagnostic interface](https://github.com/UsrBinLuna/kernel_samsung_galileo/blob/f1b680406835a7c011ca91e775cb5e73444475fa/drivers/battery_v2/p9222_charger.c#L2853-L2859) reads receiver output. The original factory menu's exact implementation is unverified. Our Wear OS power supplies exposed no separate receiver reading.
- **Charger.** On this port, [charger current_now](https://android.googlesource.com/kernel/exynos/+/5e0f4b78db1043d1eff0a4f45ae8912fe9c4e793/drivers/power/supply/s2mpw02_charger.c#433) reads a selected charging setting. It stayed at 175 mA throughout [25 docked observations](data/charger.csv). The signed gauge showed +192, +190, +173, +147 and +191 mA, with visible changes about four seconds apart. A separate undock check held +174 mA for about four seconds before switching to −15 mA.
- **Battery gauge.** The [Wear OS driver](https://android.googlesource.com/kernel/exynos/+/5e0f4b78db1043d1eff0a4f45ae8912fe9c4e793/drivers/power/supply/s2mpw02_fuelgauge.c#380) and [Samsung reference](https://github.com/UsrBinLuna/kernel_samsung_galileo/blob/f1b680406835a7c011ca91e775cb5e73444475fa/drivers/power/s2mpw02_fuelgauge.c#L442-L477) read the same signed RCUR channel. Both return zero for average current. The read functions contain no minutes-long smoothing. After a longer charge we observed inconsistent signs for over two minutes. A subsequent apparent 4.8 mA was inconsistent with raw charge loss equivalent to 22.3 mA. Exclude that interval from claims of improvement.
- **Capacity and age.** The [Tizen battery manager](https://github.com/UsrBinLuna/kernel_samsung_galileo/blob/f1b680406835a7c011ca91e775cb5e73444475fa/drivers/battery_v2/sec_battery.c#L2022-L2065) can select profiles based on age. The Wear OS supply checked here exposed neither a reliable cycle count nor measured usable capacity. Differences in model tables do not establish which profile the chip uses. No battery calibration or charging limits were changed.

All charge-derived estimates use recovered native steps × [472 mAh nominal capacity](https://www.samsung.com/sg/business/watches/galaxy-watch/galaxy-watch-r800-sm-r800nzsaxsp/) × 3,600 ÷ 4,096 ÷ elapsed seconds. Both methods depend on the same internal gauge. Across a separate 25-minute normal boot with Wi-Fi up and zero full suspends, five-minute direct means fell from 34.72 to 27.72 mA. Raw charge lost 25, 25, 25, 25 and 23 steps in those windows. The longer drift remains unexplained.

## What stayed installed

The [reduced-polling display and dock helpers](../../power-helpers/README.md) stayed on the test watch. We removed the recorder and confirmed the normal suspend blocker, default sleep-domain controls, 178 MHz bus and working Wi-Fi on a fresh boot. The trial involved no new flash or Wi-Fi driver changes. Earlier full-sleep experiments on this port could freeze. We do not recommend making full suspend permanent from these readings.

[Other subsystem tests](subsystems.md) · [Run the calculations](README.md#check-the-numbers)
