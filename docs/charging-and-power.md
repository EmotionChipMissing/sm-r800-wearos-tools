# Charging AOD, pixel shifting and power

These observations come from a Bluetooth-only **SM-R800** using Depth118’s Wear OS 3.5 v1.0 port.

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

## Short Wi-Fi current comparison

The watch was unplugged, Bluetooth was off, the dim face was visible, and experimental deep sleep was off. The two conditions were recorded on a single boot for five minutes each. Samples from the first 15 seconds of each condition and samples outside the intended Wi-Fi state were discarded.

| Condition | Valid samples | Mean | Median | Sample range |
| --- | ---: | ---: | ---: | ---: |
| Wi-Fi connected | 55 | 45.0 mA | 37 mA | 30–106 mA |
| Wi-Fi off | 57 | 41.2 mA | 38 mA | 34–117 mA |

The means differed by 3.8 mA. The medians were close and the ranges overlapped. This single short run is insufficient to predict overnight battery life.
