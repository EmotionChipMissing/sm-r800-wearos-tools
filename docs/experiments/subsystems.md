# CPU, display and storage checks on the SM-R800

17 December 2026 · [Three-phase sleep trial](standby.md) · [Watchdog and rotation patches](../../power-helpers/README.md) · [Index](README.md)

## Which changes helped?

| Change | Evidence on one watch | Decision |
|---|---|---|
| Skip expensive display watchdog work on quiet polls | Settled helper CPU fell from 2.30–2.31% of one core to 0.24%. | Kept on the test watch. |
| Sample orientation less often on a stable charger | [Stationary sensor interrupt rate](hardware.md#sensor-hub-and-dock-rotation) dropped from 4.472/s to 0.309/s. | Kept with a slower response to turning on the dock. |
| Read the display interrupt counter directly | Read functions used 3 CPU ticks versus 31 over 48 reads each. | Optional prototype. Full recovery loop untested. |
| Request 89 MHz on the display bus while dark | Short windows differed by about 2.6 mA, with unequal CPU activity and no final control. | Returned to 178 MHz. |
| Slow eMMC polling | Simulated only. Expected saving unknown. | Left the storage and SDIO paths unchanged. |
| Enable full suspend | [Three-phase test](standby.md) confirms sleep. Including recovery cuts the apparent saving to about 4.5 mA. | Restored the normal suspend policy. |

## Separating the watchdog from system load

The original three-second display loop looked up process IDs and process age even when no recent compositor error required a decision. The revised loop checks the frame interrupt and error timestamp first. In two controlled comparisons the original quiet path took 297 and 291 CPU ticks. The revised path took 32 and 33. Those runs omitted waits and recovery actions. They measure CPU work in that loop only.

| Off charger with display off | Duration | CPU busy across both cores | Watchdog share of one core |
|---|---:|---:|---:|
| Original, settled | 51.43 s | 3.53% | 2.31% |
| Original, repeat | 27.41 s | 3.41% | 2.30% |
| Revised during startup | 25.39 s | 49.75% | 0.32% |
| Revised, settled | 24.68 s | 3.46% | 0.24% |

The revised helper and its waited children used 14 ticks at 100 Hz across both samples. Whole-watch CPU demand barely changed in the settled windows. We had also removed an unsupported Fitbit app between configurations. The checks cannot isolate whole-watch savings or establish a cause for battery drain.

An earlier docked sample reached **97.9% CPU busy** for 53.84 s during concurrent Play Store downloads, Play services and system work. A later docked sample measured 19.29%. The activity subsided before removal from the dock. A separate Play Store start coincided with a setup component binding to its service. The same processes remained about 31 minutes later, with just 1.31 CPU-seconds added to the Store UID. This sequence gives little support for a continuous crash or sign-in loop. Check the job and exit histories before restricting sync.

## 89 MHz versus 178 MHz

These frequencies refer to the **display subsystem bus**. The counters cannot establish OLED refresh rate or per-rail power. The [Tizen reference](https://github.com/UsrBinLuna/kernel_samsung_galileo/blob/f1b680406835a7c011ca91e775cb5e73444475fa/arch/arm64/boot/dts/exynos/exynos9110.dtsi#L1584-L1594) has an 89 MHz default request and an initial 178 MHz value. This Wear OS build requested 178 MHz even with the screen off. Both supported 89 MHz.

A bounded docked experiment recorded 6.384 seconds at 89 MHz and one transition each way. Wi-Fi remained up. Touch and display returned. The early wake left the automatic timeout path untested. An initial unplugged attempt aborted before any clock switch because CPU load was still high.

| Unplugged retry, seconds 8–18 in darkness | 178 MHz | 89 MHz |
|---|---:|---:|
| Time-weighted indicated discharge | 56.59 mA | 54.03 mA |
| Gauge range | 55–59 mA | 53–55 mA |
| CPU busy | 10.45% | 7.26% |
| Wi-Fi bytes transferred | 0 | 0 |

The CPU stayed awake in maintenance mode with WLAN down. The bus remained at 89 MHz for 19.15 seconds until an unexpected wake, which also prevented the final 178 MHz repeat. The last sample before switching had already reached 53 mA. We confirmed the normal clock and Wi-Fi after restart. Normal Wear OS later recorded a quiet two-minute mean of 22.25 mA at 178 MHz. Neither test establishes a benefit from lowering the bus frequency. The experimental clock path remained disarmed. There is no clock-changing download here.

## Storage traffic and timers

At ordinary screen-off idle, two roughly 32-second windows gave 33.64 and 23.72 mA. Core idle residency exceeded 95% in both. The display recorded no interrupts, and the normal kernel blocker prevented full suspend. The higher window had more storage traffic and time at top CPU frequency. These counters cannot assign a cost to either.

One interrupt on the eMMC controller appeared in 89 of 90 quiet one-second bins without a change in read sectors, write sectors or disk-busy time. It also occurred at the lower current. On this board the eMMC path uses controller 13500000 and the Wi-Fi SDIO path uses 13550000. The [port tree](https://github.com/Depth118/galaxy-watch-wearos/blob/732c777f065e584fd8f87495c5beb7a333573ba1/src/dt/r800.dts#L2924-L2938) enables card-presence polling. The [Samsung reference](https://github.com/UsrBinLuna/kernel_samsung_galileo/blob/f1b680406835a7c011ca91e775cb5e73444475fa/arch/arm64/boot/dts/exynos/exynos9110-tizen_galileo_large_bt-r11.dtsi#L118-L137) also describes non-removable storage. We have no command trace identifying the exact interrupt source.

A PC-only prototype doubled the polling interval on the selected eMMC host. The mock produced 45 checks instead of 90 over 90 seconds. A separate device tree experiment preserved the 48 checked Wi-Fi properties. Neither candidate ran on the watch. Changing early storage detection could affect boot and resume, and normal suspend preparation already cancels polling. We retained the original storage and radio paths.

For replication, let the watch settle off the charger and collect ordinary idle on both sides of any change. Report the wake burst, charge level and time since last charge. Keep any raw logs with identifiers private.
