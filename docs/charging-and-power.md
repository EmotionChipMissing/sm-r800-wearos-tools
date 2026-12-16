# Charging AOD, pixel shifting and power

These observations come from a Bluetooth-only **SM-R800** using Depth118’s Wear OS 3.5 v1.0 port.

The [December sleep and current report](experiments/sleep-and-current.md) covers the separate AOD-off comparison and the limitations of the fuel gauge. The [hardware report](experiments/hardware.md) covers charger rotation, sensor interrupts and the display experiments.

## Always-on display while charging

On the tested build, `WearDisplayService` reset its charging override when Android restarted. With native AOD enabled and the watch on the dock, the following authorized ADB command allowed the face to enter `DOZE` after the normal screen timeout.

```sh
adb -s WATCH_SERIAL shell dumpsys WearDisplayService disable_aod_while_plugged false
adb -s WATCH_SERIAL shell dumpsys WearDisplayService
```

Passing `true` restores the service’s behavior of turning off AOD on the dock. The charging override lasts for the current Android boot.

## Pixel shifting

The port uses Android’s WindowManager burn-in protection when the persistent property `persist.debug.force_burn_in` is enabled. On the test watch, the property was `true`, WindowManager reported a nonzero last offset, and the alarm history recorded `BURN_IN_PROTECTION` dispatches. To inspect these on your watch, run:

```sh
adb -s WATCH_SERIAL shell getprop persist.debug.force_burn_in
adb -s WATCH_SERIAL shell dumpsys window policy
```

Check the `BurnInProtection` section while the face is dim. `mLastBurnInOffset` can retain a previous offset while the screen is awake. These checks show that the offset mechanism ran. The test did not measure its effect on long-term panel wear.

## AOD and deep sleep

The low-power display pipeline alternates between `DOZE` while drawing and `DOZE_SUSPEND` between updates. The DECON change in [upstream PR #26](https://github.com/Depth118/galaxy-watch-wearos/pull/26) addresses suspend attempts while the display pipeline is still drawing. The UART resume fix in [upstream PR #10](https://github.com/Depth118/galaxy-watch-wearos/pull/10) addresses a separate Bluetooth-related suspend issue.

```sh
adb -s WATCH_SERIAL shell cat /sys/power/mem_sleep
adb -s WATCH_SERIAL shell cat /sys/power/suspend_stats/success
```

The bracketed mode is the selected suspend mode. The successful suspend counter reports completed suspends and is more useful for checking whether the device actually reached suspend. AOD refreshes and other background work can run while the user never touches the screen.

## Wrist detection and Android Doze

The SM-R800 can show `mLightEnabled=true` and `mDeepEnabled=false` while worn. We inspected the `DeviceIdleController.LowLatencyOffBodyListener` in the tested Wear OS 3.5 framework. When `QuickDozeBlocked=false`, an off-body event enables Android deep idle. An on-body event disables it and returns the idle controller to active. This explains how the deep setting can change on the same boot after both idle modes were enabled. The [port's startup helper](https://github.com/Depth118/galaxy-watch-wearos/blob/0f865fa6adf01f85d8a5d18ccb8748441c0bb317/payload/android-helper.sh#L493-L497) also disables both idle modes during boot.

The watch's [sensor implementation](https://github.com/Depth118/galaxy-watch-wearos/blob/0f865fa6adf01f85d8a5d18ccb8748441c0bb317/src/hal/sensors_r800.c#L817-L825) translates Samsung wear events to Android sensor type 34. Android defines [1.0 as worn and 0.0 as off body](https://developer.android.com/reference/android/hardware/SensorEvent#values). To check an individual watch, compare these read-only snapshots while wearing it and after removing it. Leave it off the charger with the rear sensor clear of the surface.

```sh
adb -s WATCH_SERIAL shell dumpsys sensorservice
adb -s WATCH_SERIAL shell dumpsys deviceidle
```

In the first output, find **Samsung Wear On/Off** and compare the latest event's timestamp and value. In the second, compare `QuickDozeBlocked`, `QuickDozeActivated`, `mDeepEnabled` and `mLightEnabled`. Enabling an idle mode only makes the watch eligible to enter it. Check `mState` for the actual state. The display's dim mode and the kernel suspend counter are separate measurements.

**The watch can stay in AOD after it detects removal.** During a December 15 check on a dark desk mat, the last Samsung Wear On/Off event still read 1.0 and was over four hours old. A new 0.0 event appeared later, before a separate test with the watch on its side and the rear sensor clear. The face stayed lit during that two-minute test. The timing leaves the effect of the surface unresolved.

We then let the display time out again on battery with the watch off the wrist. We turned Bluetooth off manually to keep wireless ADB available and recorded the following readings 67 seconds after timeout.

| Check | Result |
| --- | --- |
| Samsung Wear On/Off | 0.0, off wrist |
| Android idle controller | Light and deep idle enabled, `QuickDozeActivated=true`, `mState=QUICK_DOZE_DELAY` |
| Display and power | `mScreenOn=false`, `mWakefulness=Dozing`, panel state `DOZE` |
| Wear display settings | Ambient and display doze enabled, charger disconnected |

For this symptom, check `adb -s WATCH_SERIAL shell dumpsys power` for **Display Power** after timeout. A dim face can still be visible with `mScreenOn=false`. Forcing Android deep idle while worn could affect notifications and phone connectivity.

### Battery reading during the Bluetooth test

The [SICD trials](radio-findings.md#sicd-trials-on-15-december-2026) produced these approximate discharge rates on one SM-R800. The last two rows overlap the mixed-use interval. Rates are percentage points of indicated charge per hour.

| Observation | Charge | Duration | Points/hour |
| --- | --- | ---: | ---: |
| Separate short run, AOD off, ended with an idle radio shutdown | 71% → 67% | 56 min 29 s | 4.2 |
| Longer run, mixed use | 99% → 12% | 13 h 33 min | 6.4 |
| First portion, AOD on for about four hours, notifications and vibrations | 99% → 66% | 4 h 25 min | 7.5 |
| Quieter portion, phone network absent | 58% → 24% | 6 h 30 min | 5.2 |

The wearer estimates **about 2–2.5 extra percentage points per hour with AOD on**. Treat this as a personal observation. Screen use, phone connectivity, notifications, idle policy and test length varied. These runs cannot isolate the cost of AOD or disabling SICD. A matched comparison would keep the same watch face, brightness, radios, notifications, Doze and SICD settings and change only AOD.

## Short Wi-Fi current comparison

The watch was unplugged, Bluetooth was off, the dim face was visible, and experimental deep sleep was off. The two conditions were recorded on a single boot for five minutes each. Samples from the first 15 seconds of each condition and samples outside the intended Wi-Fi state were discarded.

| Condition | Valid samples | Mean | Median | Sample range |
| --- | ---: | ---: | ---: | ---: |
| Wi-Fi connected | 55 | 45.0 mA | 37 mA | 30–106 mA |
| Wi-Fi off | 57 | 41.2 mA | 38 mA | 34–117 mA |

The means differed by 3.8 mA. The medians were close and the ranges overlapped. This single short run is insufficient to predict overnight battery life.
