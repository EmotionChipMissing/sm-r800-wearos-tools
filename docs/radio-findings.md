# Bluetooth and Wi-Fi field notes

The public discussion and additional reproductions belong in [Depth118’s SM-R800 Bluetooth issue #12](https://github.com/Depth118/galaxy-watch-wearos/issues/12).

## Reproduction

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

The later controlled SICD comparison was aborted before SICD changed because the temporary developer boot interrupted normal Wi-Fi connectivity.

### What the controller logs identify

- On the original 3 Mbps vendor library, Android repeatedly timed out waiting for `0x0803` (`HCI_SNIFF_MODE`). One wait lasted 4,003 ms. The host then aborted its Bluetooth process, and some recovery attempts timed out during startup. The opcode identifies the command that went unanswered. The logs leave open why the controller or its transport stopped responding. [AOSP HCI opcode table](https://chromium.googlesource.com/aosp/platform/packages/modules/Bluetooth/+/53abb4cb4d510de9702d895e76d77e81899fbae5/floss/hcidoc/packets/hci_packets.pdl)
- Two failures recurred with both Android device-idle modes disabled. One occurred with Wi-Fi off, and another occurred after Wi-Fi was reconnected. The full-board `SLEEP` flag was absent during this run. Android Doze and kernel suspend are separate mechanisms.
- The 1 Mbps trial recorded eight Bluetooth crashes in about 44 minutes. The adapter ended off after failed retries. The original 3 Mbps library was restored. Disabling the call profile also failed to prevent a controller error.
- One controlled SICD observation produced no crashes while SICD was disabled. The same boot remained stable for a time after SICD was restored. Most of the observation was on the charging dock, so it does not establish a SICD cause or a battery improvement.

### What is included in the AOD boot files

Merged upstream PR #10 clears latched UART interrupt status and addresses a system-resume hang with Bluetooth on. Both AOD boot files include that kernel change. The author reported 10 trial cycles without a system hang using the final patch. One suspend attempt aborted for a due alarm. A separate overnight run with an earlier revision had no system hang or reboot and recorded three Bluetooth process restarts. [Upstream UART pull request](https://github.com/Depth118/galaxy-watch-wearos/pull/10)

The AOD tests verified that the original Bluetooth vendor library was still loaded and Wi-Fi rejoined after boot. They did not establish that the recurring Bluetooth controller dropouts are resolved. Report new reproductions and filtered logs in [upstream issue #12](https://github.com/Depth118/galaxy-watch-wearos/issues/12).

## Wi-Fi and maintenance mode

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
