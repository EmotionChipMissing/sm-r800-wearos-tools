**[Download the complete Power Helpers ZIP](https://github.com/EmotionChipMissing/sm-r800-wearos-tools/releases/download/v0.4.0/SM-R800-v1.0-Power-Helpers-v0.4.0.zip)** · [SHA-256 checksum](https://github.com/EmotionChipMissing/sm-r800-wearos-tools/releases/download/v0.4.0/SHA256SUMS.txt) · [Installation and recovery guide](https://github.com/EmotionChipMissing/sm-r800-wearos-tools/blob/v0.4.0/power-helpers/kit/README.md)

For the **46 mm Bluetooth SM-R800 running Depth118 Wear OS v1.0**. Supports the original port, kept v0.2.0 Combined AOD, or kept v0.3.0 SICD Control. No build or original ROM download required. Use the named ZIP under Assets. The automatic GitHub source archives lack the boot packages.

| Change | Short measurements on one modified watch |
| --- | --- |
| Display watchdog skips unnecessary process checks | About 2.3% to 0.24% of one CPU core |
| Charger rotation samples less often once stable | About 4.47 to 0.31 sensor interrupts per second |

Rotation may take about 16 seconds after turning the docked watch. Actual battery-life gains and recovery from a real display stall remain unverified. [Read the evidence and limitations](https://github.com/EmotionChipMissing/sm-r800-wearos-tools/tree/v0.4.0/power-helpers).

**Experimental boot write.** Both changes have run on hardware. The packaged installer and boot images were tested offline only. A failed write may prevent boot and wireless recovery. Back up first. Check that the watch can enter Download (Wireless). Do not use on Tizen, other models or custom boot builds.

The kit requires Python 3.11+, ADB and a Wi-Fi PC. It includes a read-only preflight, three matching boot and rollback pairs, a one-boot trial and an optional keep command. **Stage over ADB before flashing.** Record the original profile for rollback. The original helper files remain in place. The interrupt-reader prototype is excluded. No maintenance shell is required.

Thanks to [Depth118 and the upstream contributors](https://github.com/Depth118/galaxy-watch-wearos) for the port and wireless download tooling.

**ZIP SHA-256** `e0996c52df2d639d3fedbf9b1cff87a38bc5947360d802883b581bd0c48f8be1`
