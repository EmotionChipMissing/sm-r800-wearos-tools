# Background work, wakeups and the display watchdog

[Experiment index](README.md) · [Selected current samples](data/windows.csv) · [How to interpret the gauge](sleep-and-current.md)

The best evidence for high **short-term** draw came from waking the screen and from work scheduled while the screen was dark. Neither explains the entire sleeping current. These measurements came from ordinary boots with Wi-Fi available, Bluetooth and AOD off. The system was typically awake under a kernel wake lock.

## Screen wakes

One motion wake lasted 51.85 s. Discharge rose from 25 to 116 mA at the first monitor reading, then stayed around 55–61 mA. The five seconds surrounding the wake used 55% of available CPU capacity. A separate tilt wake lasted 2.91 s and coincided with 107 mA. We could not establish whether the user had moved the watch.

Another roughly 62 s screen wake peaked at 162 mA. The first 90 s after the display went dark averaged 20.89 mA. Several minutes later, twelve consecutive readings were 9–11 mA. The PC was attached during part of the earlier window. Match time since screen off and the debugging connection before comparing changes.

Five more increases of at least 10 mA occurred over 128 s with the display off. Only one followed obvious Play Store work. No single process, network transfer, graphics interrupt or storage burst explained the others. Some jumps survived a lighter recorder. The cause remains open.

## Play Store authentication and scheduled jobs

**Sign-in retries.** The Store prepared a background log upload approximately every 60.5–61.4 s and then deferred it. Google Play services logged `BadAuthentication` between those events despite validated Wi-Fi. One attempt used 537 ms of Store CPU time in a second and coincided with a rise from 17 to 35 mA. Another used CPU without a comparable current jump.

Signing in to the account requested by the watch through the connected companion phone restored Play Store searches. A subsequent quiet 98.7 s observation recorded about 0.097 CPU-seconds of Store work and no repeat authentication failure. If the watch names a particular account, verify the same account on the phone and complete that prompt before considering any reset. A Bluetooth pairing entry by itself does not verify the companion sign-in.

**Later job cluster.** Seven Play Store jobs ran across about 61.11 s while the screen remained off and the PC was detached. Other system work overlapped. There was no matching authentication failure in this capture.

| Portion of the `jobs` window | Samples | Mean discharge | Maximum |
|---|---:|---:|---:|
| Before | 8 | 11.125 mA | 13 mA |
| During | 6 | 65.67 mA | 94 mA |
| After | 6 | 18.33 mA | 25 mA |
| Combined | 20 | 29.65 mA | 94 mA |

The six readings in the busy interval were 94, 45, 54, 71, 76 and 54 mA. Integrating a straight line between samples from about 70.487 to 131.597 s in the [jobs window](data/windows.csv) gives **1.06 mAh** total. Subtracting either neighboring mean over the same duration gives about **0.75–0.87 mAh** extra. Even one such event per hour would add under 1 mA on average. Its actual frequency is unknown. This is a whole-watch estimate with sparse sampling.

Two `IllegalArgumentException` entries 35 ms apart named a duplicate Gmail package key when scheduling automatic updates. Both belong to this cluster. They do not establish duplicate installations. No recurrence appeared in over ten minutes of follow-up. A later scheduled job ran for roughly 3.4 s before the manual Wi-Fi comparison. These observations give no reason to disable app updates or sync.

## Display watchdog

The original display recovery helper checked for a stall every three seconds. In 120 s its parent and waited children consumed 263 CPU ticks across 39 bursts. Many checks had no associated current spike. A trial skipped the expensive process lookup unless there was fresh, valid failure evidence. It kept the display recovery path and the separate timeout safeguard.

| Run | CPU time as a share of one core |
|---|---:|
| Original helper, about 77 min | 2.115% |
| Trial, 145 ticks or 1.45 CPU-seconds over 486.54 s | 0.298% |

The trial passed 756 offline decision comparisons. Two additional on-watch benchmarks compared the checks with a simulated old error, real frame counter and recovery actions removed. CPU ticks fell from 297 to 32 and from 291 to 33. Those benchmarks isolate the polling cost. The normal-use periods in the table differed in length, startup activity and time on the charger.

We checked startup, display, touch and Wi-Fi. We did not deliberately stall the physical display. System UI and Health Services each restarted once during startup. The observations do not establish the cause. The helper reverted on the next restart, and we verified the original helper hash. A battery saving and recovery from a real display fault remain unverified.

## Other leads

- A memory scan overlapped about 42 MiB of I/O in 94 s. In one trim check the measured footprint changed from 47,024 to 47,028 KiB and swap stayed at 57,484 KiB. There was no clear gain from trimming.
- We saw no matching evidence of the [reported NFC loop](https://github.com/Depth118/galaxy-watch-wearos/issues/32) in the captures checked. Separate Settings, System UI and Health Services failures do not establish a shared cause.
- Silencing six recurring service notification channels persisted through a restart. Some debugging notices share a channel. Hiding them can conceal connection status and leaves debugging enabled. We have no measured power benefit from silencing notifications.

[Return to results](README.md) · [Tests of community changes](community.md)
