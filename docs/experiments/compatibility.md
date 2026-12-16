# Setup, app compatibility and recovery

[Experiment index](README.md) · [Detailed Bluetooth and Wi-Fi findings](../radio-findings.md)

These notes describe one SM-R800 running a Pixel-derived Wear OS port paired with an Android phone. They summarize observations from setup and later troubleshooting. They do not establish compatibility with every app, phone or firmware revision.

## Setup and controls

- The Pixel Watch companion app handled setup. The older Wear OS by Google app did not discover this watch. After a phone reset, the Bluetooth bond and the companion's setup state could disagree. We were able to keep existing watch apps and data during the later pairing repair. We have no general guarantee of a lossless transfer.
- During the initial setup, an interrupted sign-in left the watch at the continue-on-phone step. On a subsequent setup, skipping the initial sign-in allowed setup to finish. Account sign-in succeeded separately. A dark screen with a working power menu or a stalled reset message was insufficient to diagnose a failed boot.
- The Pixel side-button tutorial could remain on screen while the original buttons opened the app list. The [button helper](../../button-mapping/README.md) gives the upper button the Recents role and leaves Home and Power on the lower button. The [bezel trial](community.md) preserved this mapping.
- The [Controls Tile](../../controls-tile/README.md) provided a separate swipe-accessible surface. Some shortcuts open Settings and others toggle the feature directly. The [Vibration overlay](../../vibration-overlay/README.md) restored the crashing settings page on the test watch.

## Store and health apps

| Symptom | Result on the test watch |
|---|---|
| Play Store connection error on both Wi-Fi and the phone link | Removing a stale watch HTTP proxy restored fresh searches. Search still worked with watch Wi-Fi off. That alone cannot establish how the phone routes VPN traffic. |
| Play Store requested sign-in despite a signed-in phone | Completing the prompt for the specific watch account with the companion connected restored searches. [Authentication retries and subsequent scheduled jobs](background-work.md#play-store-authentication-and-scheduled-jobs) were separate events. |
| Google Health / Fitbit could not find or link the device | Nearby-device permission and restoring connectivity did not resolve the unsupported-device outcome. The watch sometimes showed a connection error first. The exact compatibility check was not identified. |
| Google Fit | The app installed and worked for the wearer. This result cannot validate heart-rate accuracy or Fitbit support. See [sensor checks](community.md). |

## What recovery taught us

- **Bluetooth turned off** and **phone disconnected** can describe different failures. A controller timeout could lead to a Bluetooth process abort and failed retries. An unavailable phone network could instead leave the adapter on. Check the service crash count, adapter state and phone link independently.
- An experimental single-boot Android Bluetooth library suppressed Sniff Mode requests. That overlay ended before the later SICD comparison. We have no conclusive evidence for keeping the Sniff change. The later [SICD observations](../radio-findings.md#sicd-trials-on-15-december-2026) used the original Bluetooth libraries. The 1 Mbps transport and call-profile trials also failed to prevent errors.
- Wi-Fi disappearing after the display sleeps can reflect automatic phone-proxy policy. An empty scan list in maintenance mode and a previous kernel regression were **different incidents**. The first recovered after leaving maintenance. The kernel regression required a boot rollback. A Wi-Fi network retained under Saved does not prove that the radio is scanning.
- Bluetooth debugging was useful for inspecting the running watch when Wi-Fi was unavailable. The relay itself could drop. A visible USB serial port was also insufficient until the watch answered the download handshake. Neither observation establishes that a future boot write can be recovered.
- A PC hotspot sharing the wrong adapter interfered with a tunnel-mode VPN. Using the tunnel adapter as the sharing source and checking the host's connectivity allowed the private test network to operate. This depends on the PC and VPN configuration. The watch experiments do not require a published hotspot name or password.

For installation and rollback information, use the [project guides](../../README.md). The one-watch laboratory configurations and temporary recovery mechanisms described here are outside those release packages.
