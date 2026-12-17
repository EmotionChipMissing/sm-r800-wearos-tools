# How much current did the sleeping watch draw?

[Experiment index](README.md) · [Charge intervals](data/charge.csv) · [Suspend events](data/suspend.csv) · [Offline calculation](check.py)

**17 December follow-up.** The [three-phase comparison](standby.md) adds two idle controls, the cost of waking and evidence that the measured current drifts after charging. This page preserves the earlier mid-charge observations.

**Best estimate at mid-charge** — full suspend used the equivalent of **17.98 mA** at the watch's original capacity. Ordinary idle gave **19.80 mA**. The difference is about one gauge step in the shorter observation. We could verify system sleep much more precisely than we could measure its energy benefit.

## What went to sleep

The terms used by Android and the kernel cover different parts of the watch.

| Signal | What it establishes |
|---|---|
| Android idle / Doze | App work can be deferred. |
| Display `DOZE` or `DOZE_SUSPEND` | The panel is in an ambient mode. |
| WFI or C2 | An individual CPU core has entered an idle state. |
| SICD | A separate Exynos idle state disabled here for the [Bluetooth trial](../radio-findings.md). |
| Full system suspend | The elapsed clock advances while the awake clock stops. The resume log records the memory interface and domain transitions. |

In ordinary use the port's `r800helper` held its wake lock for about 4,096 of 4,110 seconds. During a separate 47-second dark interval with Wi-Fi connected and the PC detached, the CPUs were busy only 0.85% of the time and averaged 98.78% in C2. There were about 37 CPU timer interrupts per second, some storage and WLAN activity and zero display frame or Bluetooth host-wake interrupts. No single app dominated. Full suspend never occurred in that interval.

The port deliberately blocks full suspend in its normal profile. Earlier builds could freeze, including a reported freeze around 16 minutes. We tested the existing opt-in behavior for a single boot at a time and restored normal operation. While charging, `wpcd` could hold the system awake even with the experimental setting enabled. Dock tests alone could not answer the question.

## Mid-charge comparison

The watch was face up, off the charger, with Wi-Fi, Bluetooth, AOD and the screen off. The first two rows overlap. The full-suspend row came from a different boot, after brief charging. The [watchdog trial](background-work.md#display-watchdog) had expired by then.

| Mode | Gauge interval | Raw charge | Steps lost | Loss per hour | Equivalent at 472 mAh | One step |
|---|---:|---:|---:|---:|---:|---:|
| Ordinary, first 18 readings | 170.304 s | 52.66 → 52.46% | 8 | 4.129 pp | 19.49 mA | 2.44 mA |
| Ordinary, all 24 readings | 230.432 s | 52.66 → 52.39% | 11 | 4.196 pp | 19.80 mA | 1.80 mA |
| Full suspend | 322.948 s | 56.32 → 55.98% | 14 | 3.810 pp | 17.98 mA | 1.28 mA |

Here **pp** means percentage points. The step sizes illustrate resolution. They are not confidence limits. The battery's actual capacity and the fuel gauge's estimation error are unknown. Differences in charging history, the preceding wake, boot state and sample duration could account for a difference this small.

The last pre-sleep gauge reading came 221 ms before display off. The first reading on resume preceded display on. Two dark samples bracketed 321.703 s of elapsed time and just 0.108 s of awake time. Subtracting gives **321.595 s suspended**, or **99.97%** between the dark samples and **99.58%** of the wider gauge interval. The event file uses the first gauge reading as elapsed zero and the first dark clock reading as awake zero.

The Home button ended the long sleep. We excluded a 1.356 s transition near undocking and a later 0.244 s sleep interrupted by Wi-Fi. All three suspends succeeded. The driver had logged Wi-Fi power off before the long sleep. The memory interface went down and `pd-dispaud`, `pd-is` and `pd-vts` powered down and returned. No spontaneous wake or alarm refusal appeared during the long sleep. After the test the watch returned to its normal profile, with touch, display and Wi-Fi working. This trial required no firmware write.

The raw kernel timestamps can pause during suspend. In the captured trace, each jump in elapsed minus awake time had a corresponding memory-interface resume marker. We applied the elapsed offset on the resume side of each gap and checked it against the meter samples. The public event table includes the key endpoints, so readers can repeat the subtraction without relying on the kernel timestamps alone.

## Earlier runs and rejected comparisons

| Observation | Interpretation |
|---|---|
| 615.906 s asleep in 625.035 s dark, about 98.5% | Four successful suspends in the broader trace, three early aborts and no resume failure. The displayed change from 86 to 84% was too coarse. |
| 1,205.276 s asleep in 1,207.017 s, about 99.86% | Soon after charging, 95.38 → 92.18% implied about 45 mA using the printed change. The two parts implied about 53 and 38 mA. Charging history and gauge settling limit comparison with the mid-charge run. |
| 413.736 s asleep in 420.347 s from first entry to Home wake | Three memory-interface power-down cycles, all three domains restored. The gauge started pinned at 100%. We excluded this run from the current comparison. |

Two early aborts in the first trace reported `alarmtimer` returning `-16` and one involved an event-poll wake. Two more timer refusals occurred near an RTC wake in the domain run. A pending system deadline can cause this even without a user alarm. Multiple suspend entries can happen while the display stays dark. Charging events, the RTC and the hub interface also appear in wake traces. The successful long sleep gives no evidence that repeated alarm refusals explain the entire drain.

## What the gauge can measure

On this build, `current_now` returned signed current in mA, negative while discharging. Tables and CSVs show discharge as a positive magnitude. `current_avg` stayed at zero. Charger limits and the `charge_now` mode value could not provide an integrated discharge reading. We found no verified coulomb counter. Sampling stops while the CPU is suspended. Averaging the values either side of sleep would mostly describe the wake transitions.

The [S2MPW02 driver](https://android.googlesource.com/kernel/exynos/+/5e0f4b78db1043d1eff0a4f45ae8912fe9c4e793/drivers/power/supply/s2mpw02_fuelgauge.c#336) provides the conversion used for this estimate. For these raw state-of-charge readings, each reported hundredth maps back to one step index.

```text
reported hundredths = floor(10000 × step index / 4096)
equivalent mA = steps lost × capacity in mAh × 3600 / (4096 × elapsed seconds)
```

Use the raw readings, never the rounded watch-face percentage. The [original specification](https://www.samsung.com/sg/business/watches/galaxy-watch/galaxy-watch-r800-sm-r800nzsaxsp/) supplies the 472 mAh assumption. If usable capacity is lower, the calculated mA scales down proportionally under this model.

- Over 310.54 s awake, 256 sampled currents averaged 66.01 mA. The printed 90.91 → 89.64% change implied 69.49 mA, about 5.3% higher. This agreement in one interval cannot calibrate a sleeping watch.
- After 15 seconds on the dock, four readings still showed +174 mA and 4,002 mV after removal before discharge appeared at −15 mA and 3,935 mV. Eighteen of 25 value changes were about four seconds apart. Others took around 4.25 or eight seconds. Repeated reads often returned cached data.
- In a separate trial 69 of 78 samples had the wrong polarity for an unplugged watch. We rejected that run. Briefly docking to signal readiness can contaminate the experiment.
- The initial **4.8 mA** observation did not reproduce consistently. A 97.1 s interval averaged 7.70 mA with 16 zero readings. Two short blocks averaged 4.26 and 4.90 mA, while a fresh 8–22 s window averaged 34.04 mA. These are poor predictors of sustained consumption.

Three [Wi-Fi-connected windows](data/windows.csv), each with 38 samples over about 370 s and the PC detached, averaged **17.42, 15.71 and 7.66 mA**. All three lost **0.44 pp** of printed raw charge, equivalent to about 20.2 mA using the printed difference. Missed bursts, gauge smoothing and the charge model remain possible explanations. Only independent current measurement could resolve the absolute draw.

## Wi-Fi and debugging

An automatic Wi-Fi toggle reversed within about 71 ms at the policy level. The driver showed only 0.954 s powered down. We dropped that comparison. The caller responsible for the reversal was unclear.

Switching Wi-Fi off manually gave **242.4 s** of verified dark time with radio power commanded off. We compared the first three minutes with another dark interval after reconnection on the same boot. Both had Bluetooth and AOD off, PC detached and zero system suspends. [Matched samples](data/wifi.csv) differed in timing by at most 0.100 s. The display had been lit for 13.9 s before the off run and 48 s before the connected run.

| Within 180 s after display off | Wi-Fi off | Wi-Fi connected |
|---|---:|---:|
| Samples | 18 | 18 |
| Mean / median sampled discharge | 8.67 / 8.0 mA | 9.28 / 7.5 mA |
| Raw loss over about 170.3 s | 0.20 pp | 0.19 pp |
| Mean / median after the first minute | 6.50 / 6 mA | 6.92 / 6 mA |
| Raw loss after the first minute | 0.12 pp | 0.12 pp |

The 0.01 pp difference is smaller than one native step. This comparison cannot exclude small Wi-Fi costs or the effects of active traffic and weak signals. It gives little reason to risk changing the recovery driver.

[Six 47-second windows](data/adb.csv) alternated the PC debugging connection in both orders, with Wi-Fi on throughout. The three attached windows averaged 24.1 mA, 3,642 radio bytes and 59.7 SDIO interrupts each. Detached windows averaged 20.9 mA, 626 bytes and 10.7 interrupts. Medians were closer and background work varied. For future measurements, log locally and detach the PC before the quiet interval.

[Background work and spikes](background-work.md) · [Hardware investigation](hardware.md) · [Index](README.md)
