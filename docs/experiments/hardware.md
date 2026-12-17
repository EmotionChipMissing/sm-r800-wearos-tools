# Power domains, regulators, sensors and the display

[Experiment index](README.md) · [Regulator table](data/regulators.csv) · [Sleep measurements](sleep-and-current.md)

**17 December follow-up.** See the [display bus and eMMC trials](subsystems.md) and [source patches for the watchdog and dock rotation](../../power-helpers/README.md).

**One repeatable improvement was reducing sensor traffic on the charger.** The investigation has yet to identify a specific rail responsible for the remaining off-dock current. The experiments below included temporary changes that could disable the display or prevent recovery on a different build. They are research results only.

## Tizen reference and the live board

Samsung's [shared source import](https://github.com/UsrBinLuna/kernel_samsung_galileo/blob/f1b680406835a7c011ca91e775cb5e73444475fa/arch/arm64/boot/dts/exynos/exynos9110-tizen_galileo_large_bt-r11.dts) includes a GALILEO-LARGE-BT revision 11 board matching the live Exynos 9110 board identifiers. The import came from R810XXU1GUJ3 and covers both sizes. The original software on this watch was R800XXU1GWE2. A version difference remains possible.

We checked 36 selected reference files against their Git object IDs and compared regulator names, voltage limits, modes, flags and timing with the running device tree. Generated node names and phandles were excluded.

- **166 of 167 compared properties matched** across 34 regulators. [LDO29](https://github.com/UsrBinLuna/kernel_samsung_galileo/blob/f1b680406835a7c011ca91e775cb5e73444475fa/arch/arm64/boot/dts/exynos/exynos9110-tizen_galileo_large_bt-r11.dtsi#L702) is 3.3 V, always-on and boot-on in both. The initial mode was 3 in the reference and 2 in Wear OS. The [driver](https://github.com/UsrBinLuna/kernel_samsung_galileo/blob/f1b680406835a7c011ca91e775cb5e73444475fa/drivers/regulator/s2mpw02-regulator.c#L43) describes normal and TCXO-controlled modes. The attached load and actual mode during sleep remain unknown.
- Both implementations target the same changes on suspend for BUCK2 and BUCK3, respectively 1.35 → 1.30 V and 2.00 → 1.85 V. The awake voltages matched the normal targets. We lack a physical sleep-voltage reading.
- Fourteen enabled entries had zero listed users in the docked snapshot. These include supplies associated with eMMC, the panel and the BCM47758 sensor/GNSS device. The port skips late cleanup because the dependency list is incomplete. **Do not treat zero users as permission to switch off a rail.** Empty cells in the CSV indicate missing properties.

## What stays active

The [full suspend test](sleep-and-current.md#mid-charge-comparison) recorded memory-interface shutdown and successful display/audio, imaging and voice-trigger power-domain transitions. Those on-chip blocks are distinct from external supplies.

During separate awake idle checks, ABOX had released DRAM, all 14 PCM endpoints were closed and the codec and heart-rate supplies read disabled. The GPU, display and USB drivers reported runtime suspension. The storage and SDIO paths reported active. The memory and internal buses stayed at their configured minima of 421 and 100 MHz for 99.48 s. A display request of 178 MHz versus an available 89 MHz setting could persist even with the block gated. Driver state and requested frequency alone cannot establish electrical consumption. We left the buses, regulator configuration and radio drivers alone.

## Sensor hub and dock rotation

The decoded [Samsung hub image](https://github.com/UsrBinLuna/kernel_samsung_galileo/blob/f1b680406835a7c011ca91e775cb5e73444475fa/drivers/sensorhub/brcm/bbdpl/mainhub_21091500.h), including its final null byte, exactly matched 1,231,630 bytes of the local Wear OS installation archive. The live protected file had the same size. Its contents could not be verified independently. The port's SSP driver explicitly tells the hub when the application processor resumes. Suspend requests stay asynchronous. We found no evidence to remove that notification or replace the firmware.

The helper maintains four streams for wrist up, wrist down, wear state and steps. Android can filter delivery while those streams continue. A zero raw sensor mask cannot establish that the hub is off. Off the charger we saw **zero** `ttyBCM` interrupts in 68.21 s with the display dark. The charger rotation helper was a much clearer source of traffic.

| Stationary dock, panel dark | Seconds | Sensor interface interrupts | Per second |
|---|---:|---:|---:|
| Original helper | 32.87 | 147 | 4.472 |
| Revised helper | 51.78 | 16 | 0.309 |

The revised helper checks for charger arrival every three seconds, confirms initial orientation twice and samples about every 15 seconds once stable. While docked it checks for removal about once a second. Rotating the watch on the dock may take roughly 16 seconds plus scheduling time to register. The simulation made 41 requests in 600 steady iterations versus 600 originally.

On hardware, the interrupt rate fell **93.1%**. The second sample was closer to boot. We verified sideways orientation and return to upright on removal. Changes between two docked orientations were simulated only. The revised helper was retained on the test watch. This measurement says little about battery use away from the dock.

## Display and touch experiments

**Touch controller.** With the panel off, WLAN down, Bluetooth and AOD off at setup and the normal suspend blocker active, the ZTM620 successfully entered gesture mode and returned to normal. We discarded four seconds per phase and time-weighted the remaining current samples.

| Phase | Retained time | Mean discharge | Median | CPU busy |
|---|---:|---:|---:|---:|
| Normal touch before | 20.4 s | 42.87 mA | 40 mA | 12.5% |
| Gesture mode | 31.1 s | 32.34 mA | 32 mA | 6.4% |
| Normal touch restored | 19.3 s | 34.84 mA | 30 mA | 8.8% |

At comparable CPU activity the respective means were 43.05, 32.50 and 30.99 mA. The later control was already lower than gesture mode. Startup settling can explain much of the apparent gain. We kept normal touch and verified touch and vibration after return.

**Panel power.** The OLED received sleep commands while the 3.3 V and 1.8 V supplies associated with LDO20 and LDO21 remained enabled. In the [port's device tree](https://github.com/Depth118/galaxy-watch-wearos/blob/732c777f065e584fd8f87495c5beb7a333573ba1/src/dt/r800.dts), the reset and supply links sit on the display interface. The panel power path can skip changes when it lacks a reset pin. The [Samsung reference](https://github.com/UsrBinLuna/kernel_samsung_galileo/blob/f1b680406835a7c011ca91e775cb5e73444475fa/arch/arm64/boot/dts/exynos/exynos9110-tizen_galileo_large_bt-r11.dtsi#L293-L306) also includes input lines. Copying that whole list or assuming each supply starts with a zero reference count could break the display.

We built a test-only kernel path to isolate both panel supplies temporarily and restore them. Several attempts were interrupted by startup work or the debugging prompt, or produced invalid current signs after docking. For the later off-dock run, a physical Home press signaled readiness. Each phase used a wake and return to screen off. The comparisons below cover awake screen-off idle.

| 18–30 s after display off | Mean discharge | Median | CPU busy |
|---|---:|---:|---:|
| Ordinary before | 29.61 mA | 27 mA | 6.74% |
| Both supplies isolated | 17.81 mA | 17 mA | 5.96% |
| Ordinary restored | 23.82 mA | 15 mA | 6.20% |

The restored median was lower than the isolated one. An alternate 8–22 s comparison gave 19.28 versus 19.91 mA. First-wake timing differed and a later burst affected the mean. This does not isolate a reliable panel saving or reproduce a sustained 4.8 mA floor. The display, touch and Wi-Fi worked afterward. The experimental switch was left off. There is no recommendation to cut these supplies or to change the wireless recovery path.

[Background work](background-work.md) · [Community tests](community.md) · [Index](README.md)
