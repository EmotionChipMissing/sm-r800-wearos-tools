# Measurement files

[Field results](../README.md) · [Run the offline checks](../README.md#check-the-numbers)

These are selected, overlapping observations from one watch. Do not concatenate the rows to estimate daily runtime. Sampled draw is the positive discharge magnitude. The charger file uses the signed reading. Raw percentages come from the fuel gauge. A difference of 1 pp means one percentage point.

## 17 December

[Three-phase comparison](../standby.md) · [Chart](standby.svg) · [Other subsystem results](../subsystems.md)

- [Standby windows](standby.csv) give raw gauge boundaries for three runs. Only the final run has two idle controls. Times for that run share a zero at the first dark screen after undocking. The direct mean column is blank for intervals lacking a comparable awake control. Millisecond boundaries retain the precision of the kernel log. Durations are rounded separately.
- [Phase events](standby-events.csv) mark the settling, release, wake timer and completion events. [Direct readings](standby-samples.csv) contain all 146 observations from darkness through the last control. The awake clock excludes full suspend. The two clocks can differ by a millisecond through rounding. CPU, storage and radio counters are relative to the first reading. No samples were invented inside the suspend gap.
- [Docked readings](charger.csv) use a separate zero at the start of the short check. Positive signed readings mean the gauge indicated charging. The charging setting is a register selection.

## Earlier comparisons

| File | Meaning |
|---|---|
| [charge.csv](charge.csv) | Two nested ordinary-idle intervals and one separate full-suspend interval. Percentages are printed by the driver. The checker recovers native steps before converting to equivalent current. |
| [suspend.csv](suspend.csv) | Events from the full-suspend interval. Elapsed milliseconds start at the first gauge reading. Awake milliseconds start at the first dark clock reading. Empty fields mean the event supplied no such measurement. |
| [windows.csv](windows.csv) | Elapsed seconds from each window's first sample. Early, middle and late are three Wi-Fi-connected windows. The jobs window includes eight pre-job samples, six inside the scheduler interval and six after it. Manual off contains all 24 Wi-Fi-off readings. |
| [wifi.csv](wifi.csv) | Seconds since display off. The first 18 manual-off readings are paired with 18 Wi-Fi-on readings. The cumulative drop in each group starts at its first sample. |
| [adb.csv](adb.csv) | Six 47 s observations. The first three alternate attached, detached, attached. The next three reverse the order. The CPU column is percent busy. Radio bytes, SDIO interrupt count and storage KiB are per observation. |
| [regulators.csv](regulators.csv) | One row per compared supply. A match means agreement across the selected properties. Live limits are in microvolts. Mode is the initial configuration. Enabled state and listed users are a snapshot on the charger. |

The checker reads these files locally. It covers the comparisons supported by the included data. It cannot independently verify the original hardware events, identify an individual app's energy consumption or measure the battery's present capacity.
