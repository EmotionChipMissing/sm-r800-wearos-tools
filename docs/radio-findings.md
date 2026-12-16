# Bluetooth and Wi-Fi field notes

The public discussion and additional reproductions belong in [Depth118’s SM-R800 Bluetooth issue #12](https://github.com/Depth118/galaxy-watch-wearos/issues/12).

## SICD trials on 15 December 2026

**Zero Bluetooth service crashes across two adapter-on intervals of 5 h 47 min and 9 h 38 min on one boot.** The watch still experienced phone link interruptions. A second watch and a matched control run would help test the result.

[Get the experimental SICD Control kit](https://github.com/EmotionChipMissing/sm-r800-wearos-tools/releases/tag/v0.3.0) and read the [installation and rollback guide](../sicd-control/README.md). The public build uses a different app identifier and matching startup hashes. The local prototype ran on the watch. The public package passed offline checks. The kit leaves the separate idle radio override to the user.

The test watch ran Depth118 v1.0 with the AOD clock changes, the original 3 Mbps Bluetooth vendor library and the original Android Bluetooth library. Sniff mode was available. A local boot helper applied the SICD setting after Android finished starting. The v0.2.0 AOD downloads do not include this helper. SICD is an Exynos idle state. Android Doze and full system suspend have separate controls.

### Three tests on the same watch

| Test | Observation |
| --- | --- |
| Unplugged, SICD off for 15 min 12 s, then restored on the same boot | No crashes in the first phase. About 30 s after restoring SICD, the controller failed to answer `0x0803` (Sniff Mode). Android counted the first crash within 52 s and nine by 9 min 18 s, including failed restarts. |
| Unplugged, SICD off for 56 min 29 s, AOD off | Zero crashes. On entering Android idle, Wear OS logged `OFF_USER_ABSENT` and shut Bluetooth down. The test stopped and restored SICD. |
| SICD disabled after normal startup, idle radio override applied | Zero Bluetooth crashes. The first interval lasted 5 h 47 min, starting on the dock and continuing on battery. After a manual Bluetooth toggle for Wi-Fi diagnostics the adapter remained enabled for a further 9 h 37 min 41 s, until a second manual shutdown. Both process exits followed the Settings actions and were recorded as `EXIT_SELF`. |

The first trial always ran the disabled phase first. The longer run also changed the idle radio policy, and time on the charger differed. The tests cannot isolate SICD as the cause. See the [power observations](charging-and-power.md#wrist-detection-and-android-doze) for the battery readings and wrist sensor behavior.

### What actually disconnected

At the 5 h 20 min checkpoint the controller history covered the preceding 4 h 42 min. It contained four disconnections, four successful Classic reconnects and zero controller hardware error events. The Wear OS companion proxy, which provides the watch's network connection through the phone, reported five gaps in that window.

| Controller record | Radio link gap | Companion proxy gap |
| --- | ---: | ---: |
| Remote power off (`0x15`) | 18 min 43 s | 18 min 47 s |
| Remote power off (`0x15`) | 4 min 23 s | 4 min 27 s |
| Remote power off (`0x15`) | 7 min 37 s | 7 min 41 s |
| Connection timeout (`0x08`) | 1.84 s | 2.75 s |
| No further radio disconnect | None recorded | 3.41 s |

The first three events are consistent with Bluetooth being switched off on the phone during testing. The cause of the brief timeout is unknown. A proxy entry of `CONNECTED [NO INTERNET]` still indicates a connected proxy. [Bluetooth SIG controller error codes](https://www.bluetooth.com/wp-content/uploads/Files/Specification/HTML/Core-61/out/en/architecture%2C-change-history%2C-and-conventions/controller-error-codes.html)

During the second interval, Android recorded a 6 h 30 min gap in the phone-provided network. Phone internet may have been off. The retained proxy history also showed three later interruptions of about 44 s, 17 min 46 s and 28 s. Each recovered. The controller summary was unavailable after the manual shutdown, so these gaps cannot establish a radio disconnect. The crash count remained zero. Keep Bluetooth enabled while collecting controller evidence if possible.

### Checking a dropout on another SM-R800

Use the watch's authorized ADB connection. Record a baseline and repeat these read-only checks immediately after a dropout, before restarting or toggling Bluetooth.

```sh
adb -s WATCH_SERIAL shell cat /sys/power/cpupm/sicd
adb -s WATCH_SERIAL shell dumpsys bluetooth_manager
adb -s WATCH_SERIAL shell dumpsys WearConnectivityService
adb -s WATCH_SERIAL shell dumpsys deviceidle
adb -s WATCH_SERIAL shell settings get global user_absent_radios_off_for_small_battery_enabled
```

Compare the Bluetooth crash counter on the same boot, the time since enable, **Bluetooth Radio Power History** and **Proxy Connection History**. A rising crash count and startup timeouts indicate a different failure from a radio policy shutdown. For the latter, check the following.

- **`OFF_USER_ABSENT`**. On this build, setting `user_absent_radios_off_for_small_battery_enabled` to `0` changed the observed idle decision to `ON_AUTO`. The connected phone stayed linked during a repeat transition to idle. The flag affects both Bluetooth and Wi-Fi, so it can increase power use. Controller crashes still recurred with this override alone.
- **`OFF_SETTINGS_PREFERENCE`**. Check Bluetooth in Wear OS Settings. In our tests a tile could turn the adapter on while the saved preference stayed off.
- **`OFF_NO_REQUESTS` under Wi-Fi**. Wi-Fi can shut down when the Wi-Fi page sleeps and the phone proxy is available. Losing wireless ADB alone does not establish a Bluetooth failure.

To repeat the **idle radio** test on this build, first save the value returned by the last command above. Only try the following override if the radio history shows `OFF_USER_ABSENT`.

```sh
adb -s WATCH_SERIAL shell settings put global user_absent_radios_off_for_small_battery_enabled 0
```

Allow the watch to idle normally and check the next radio decision. To undo the test, if the original result was `null`, run `adb -s WATCH_SERIAL shell settings delete global user_absent_radios_off_for_small_battery_enabled`. Otherwise use the same `settings put` command with the original value. This setting leaves SICD unchanged.

Share only the relevant counts, reasons and durations. Note whether the watch was worn, charging or away from its phone, and whether someone toggled Bluetooth. Keep full dumps and controller captures private.

## Earlier reproduction

- Watch tested was the Bluetooth-only Samsung Galaxy Watch SM-R800, Wear OS 3.5 v1.0, kernel `#102`, donor build `RWDC.230905.003`.
- Phone was a Poco X3 Pro on MIUI 14.0.3. The watch was paired normally.
- With Bluetooth enabled, sometimes after several minutes of unplugged use with the screen off, the watch disconnected from the phone. The watch’s Bluetooth service then restarted repeatedly and sometimes the adapter stayed off.
- Turning Bluetooth off and back on restored the connection temporarily. An isolated restart of `vendor.bluetooth-1-0` also let Bluetooth start, followed by a controller error about 25 seconds later and repeated startup timeouts. Wi-Fi stayed associated during that restart test.

Selected lines from authenticated ADB diagnostics on November 29, 2026 are below. The crash total is cumulative for the boot. These messages show the order of failures. The exact cause of the controller error remains unconfirmed.

```text
00:06:16.166 I bt_hci: event_finish_startup
00:06:38.909 E bt_hci: Ctlr H/w error event - code:0x0
00:06:47.862 E bt_hci: startup_timer_expired
00:06:47.862 I bt_hci_timeout: 15658734
               ... repeated startup timeouts ...
Bluetooth crashed 17 times
```

## Tests and limits

An earlier comparison ended before SICD changed because the temporary developer boot interrupted normal Wi-Fi connectivity. The December 15 tests used a separate normal-boot helper.

### What the controller logs identify

- On the original 3 Mbps vendor library, Android repeatedly timed out waiting for `0x0803` (`HCI_SNIFF_MODE`). One wait lasted 4,003 ms. The host then aborted its Bluetooth process, and some recovery attempts timed out during startup. The opcode identifies the command that went unanswered. The logs leave open why the controller or its transport stopped responding. [AOSP HCI opcode table](https://chromium.googlesource.com/aosp/platform/packages/modules/Bluetooth/+/53abb4cb4d510de9702d895e76d77e81899fbae5/floss/hcidoc/packets/hci_packets.pdl)
- Two failures recurred with both Android device-idle modes disabled. One occurred with Wi-Fi off, and another occurred after Wi-Fi was reconnected. The full-board `SLEEP` flag was absent during this run. Android Doze and kernel suspend are separate mechanisms.
- The 1 Mbps trial recorded eight Bluetooth crashes in about 44 minutes. The adapter ended off after failed retries. The original 3 Mbps library was restored. Disabling the call profile also failed to prevent a controller error.
- One controlled SICD observation produced no crashes while SICD was disabled. The same boot remained stable for a time after SICD was restored. Most of the observation was on the charging dock, so it does not establish a SICD cause or a battery improvement.

### What is included in the AOD boot files

Merged upstream PR #10 clears latched UART interrupt status and addresses a system-resume hang with Bluetooth on. Both AOD boot files include that kernel change. The author reported 10 trial cycles without a system hang using the final patch. One suspend attempt aborted for a due alarm. A separate overnight run with an earlier revision had no system hang or reboot and recorded three Bluetooth process restarts. [Upstream UART pull request](https://github.com/Depth118/galaxy-watch-wearos/pull/10)

The AOD tests verified that the original Bluetooth vendor library was still loaded and Wi-Fi rejoined after boot. They did not establish that the recurring Bluetooth controller dropouts are resolved. Report new reproductions and filtered logs in [upstream issue #12](https://github.com/Depth118/galaxy-watch-wearos/issues/12).

## Wi-Fi and maintenance mode

See the follow-up [Wi-Fi scan scheduler tests](experiments/community.md) and [Wi-Fi and debugging current comparison](experiments/sleep-and-current.md#wi-fi-and-debugging). The watch kept its working Wi-Fi driver throughout those tests.

In normal mode, Wear OS may turn Wi-Fi off after a paired phone’s Bluetooth internet link becomes available. `dumpsys WearConnectivityService` reported `OFF_NO_REQUESTS` when that happened. For a direct Wi-Fi troubleshooting session, turn Bluetooth off temporarily and connect to your Wi-Fi network from the watch.

On the test watch, protected networks could accept the entered password and then sit at **Saved**. Logs from the failing router showed WPA3. The same watch joined a WPA2 network and later rejoined it after reboots. This points to testing a separate 2.4 GHz WPA2-Personal (AES) network when a WPA3 network stays at **Saved**.

In a separate test, the watch’s Play Store showed a connection error until a stale HTTP proxy setting was cleared. A fresh Play Store search then worked over the paired phone with the watch’s Wi-Fi off. Inspect any configured watch proxy before changing it, especially on a managed network.

The port’s separate maintenance flag at `/oem/r800dev/android/DEV` changes how Wi-Fi is managed and starts a root shell. In the recovery recorded here, Bluetooth ADB reached the watch while Wi-Fi was unavailable. Removing the temporary flag and restarting restored normal Wi-Fi policy. The watch then joined the hotspot and received a DHCP address. A prior experimental kernel build caused a separate Wi-Fi failure and was rolled back to the original `#102` boot image using wired Download Mode. [Upstream developer mode](https://github.com/Depth118/galaxy-watch-wearos#developer-mode)

## Collecting a crash report

Run these from an already authorized ADB connection to your own watch. Save the output soon after a dropout. Review it for names, addresses, network identifiers, or account information before posting it publicly.

```sh
adb -s WATCH_SERIAL shell uname -v
adb -s WATCH_SERIAL shell dumpsys bluetooth_manager
adb -s WATCH_SERIAL shell logcat -b events -d -s bt_hci_timeout
adb -s WATCH_SERIAL shell logcat -b crash -d
```
