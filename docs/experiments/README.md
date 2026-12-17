# SM-R800 field results · 15–17 December 2026

**Full system suspend worked. The battery benefit is still uncertain.** The [latest three-phase comparison](standby.md) measured idle before and after suspend, plus the cost of waking. The [17 December hardware results](subsystems.md) cover the 89 MHz bus, storage polling, Play Store and helper CPU time. The [two helper patches](../../power-helpers/README.md) reduced polling overhead on one watch. No new firmware image is required to review the code or reproduce these calculations.

These tests used one 2018 Galaxy Watch 46 mm Bluetooth, SM-R800, running [Depth118’s Wear OS 3.5 port](https://github.com/Depth118/galaxy-watch-wearos) with Android 11 build `RWDC.230905.003`, kernel `4.19.279-wearos`, local AOD changes and SICD disabled for Bluetooth stability. Some tests used further changes described below. Results may differ on other builds, battery ages and models. The estimates use the [original 472 mAh capacity](https://www.samsung.com/sg/business/watches/galaxy-watch/galaxy-watch-r800-sm-r800nzsaxsp/). Present usable capacity is unknown.

| Question | Strongest observation | Practical takeaway |
|---|---|---|
| [Is it actually sleeping?](sleep-and-current.md) | Android entered idle while a kernel wake lock blocked full suspend. The opt-in mode powered down all three monitored domains and the memory interface. | Check suspend counters and elapsed time. The dim face and Doze labels alone cannot answer this. |
| [Is Wi-Fi the main drain?](sleep-and-current.md#wi-fi-and-debugging) | In the final two minutes of both tests, median discharge was 6 mA and raw charge loss was 0.12 percentage points. | Leave the recovery driver alone. Close the PC debugging connection during measurements. |
| [What produced the large bursts?](background-work.md) | Seven Play Store jobs overlapped a minute with a 94 mA peak. Motion wakes also produced large spikes. | Check job history and account errors before restricting services. Several smaller spikes remain unexplained. |
| [Can we reduce polling?](hardware.md) | The charger rotation change cut observed sensor interrupts by 93.1%. A display watchdog trial used less CPU. | Both are useful engineering leads. Neither has a verified runtime benefit. |
| [Are the panel and touchscreen wasting power?](hardware.md#display-and-touch-experiments) | Temporary changes worked, but restored controls also read low. | Keep normal touch and display power behavior. There is no measured per-rail current. |
| [Which community changes worked?](community.md) | Bezel and palm gestures worked after the face became ready. Calibration requests reached the driver. Launch results varied. | Distinguish hardware observations, partial implementations and offline builds. |

## Other findings for this port

- [Bluetooth and Wi-Fi](../radio-findings.md) covers the HCI timeouts, call-profile and transport-speed experiments, SICD trials, Wear OS radio policy, protected networks and recovery. Zero service crashes did not guarantee uninterrupted phone connectivity.
- [Charging AOD, pixel shifting and wrist detection](../charging-and-power.md) includes the observed off-wrist display behavior, phone-proxy gaps and mixed-use battery history. The [clock](../../aod-clock/README.md) and [brightness](../../aod-brightness/README.md) changes address separate issues.
- [Controls](../../controls-tile/README.md), [button mapping](../../button-mapping/README.md) and the [Vibration settings fix](../../vibration-overlay/README.md) remain available separately.
- [Setup, app compatibility and recovery](compatibility.md) records pairing problems, account handoff, health app results and why we kept radio recovery separate from the experiments.

## Check the numbers

The [measurement files](data/) contain selected numerical readings, relative timing and test conditions. The [offline analysis](check.py) checks the source values and reproduces the comparisons with Python 3.11 or newer. From the repository root, run

```sh
python docs/experiments/check.py
```

No watch connection or extra packages are needed. The public data omits accounts, device identifiers, network details, notification contents and private logs. These research notes contain no new boot package. Experimental helpers depended on the test watch’s particular startup files. Use the [release guides](../../README.md) for existing supported downloads.

For a useful independent replication, report model, firmware, boot changes, charge range, time off the charger, AOD and radio states, whether the PC remained attached, elapsed and awake times, gauge endpoints and any failed resumes. Keep the same settings across both modes, alternate the order and compare more than one pair. Remove personal data before sharing evidence.
