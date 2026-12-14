# Adaptive always-on brightness

The SM-R800 panel has two low-power brightness levels. On the tested port, a brightness request during `DOZE_SUSPEND` could reach the driver while the panel’s display link could not accept commands. The kernel patch stores the latest request and applies it the next time the existing AOD update resumes that link. It uses no new kernel timer or wake lock.

The Java trial samples the light sensor on a non-wakeup alarm aligned with the AOD clock. It changes only the temporary brightness override while the display is dozing and automatic brightness is enabled. Its thresholds are 1,500 lux to switch up and 900 lux to switch back down. It clears the override when the trial ends. An interrupted or deferred sample can take another AOD refresh to reach the panel.

On the charger, a light measurement rose from 8 to 2,311 lux. The sample finished after the display link returned to suspend, and the user saw the brighter level on the following minute refresh. Off-dock battery impact and a broad range of lighting conditions remain unmeasured.

## Integrate the panel change

The [release installation kit](../aod-install/README.md) includes the tested boot patch and a prebuilt light-sensor helper.

Apply [the kernel patch](defer-hlpm-brightness.patch) to the SM-R800 port kernel source containing the `s6e36w3x01` low-power panel support. Use `git apply --check` before applying it. The verified image used the same radio driver objects, device tree and kernel configuration as the local baseline. The patch can need rebasing on other revisions. Keep the working boot image available before using a locally built one.

## Run a short light-sensor trial

Use the [repository build prerequisites](../README.md) and an authorized ADB connection. The example runs the helper for seven minutes. Choose 60–900 seconds. Enable native AOD and automatic brightness, then leave the face dim while comparing low light and a brighter light source.

```powershell
python .\aod-brightness\build.py
adb -s WATCH_SERIAL shell mkdir -p /data/local/tmp/r800-adaptive-aod-public
adb -s WATCH_SERIAL push .\aod-brightness\build\adaptive-aod.jar /data/local/tmp/r800-adaptive-aod-public/
adb -s WATCH_SERIAL push .\aod-brightness\run-trial.sh /data/local/tmp/r800-adaptive-aod-public/
adb -s WATCH_SERIAL shell sh /data/local/tmp/r800-adaptive-aod-public/run-trial.sh 420
```

The helper is a finite test. This repository does not enable continuous sampling on boot. The panel patch integrates with the port’s Linux kernel and retains that kernel source’s licensing.
