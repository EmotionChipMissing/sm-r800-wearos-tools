# Pixel-style button mapping

The [release downloads](https://github.com/EmotionChipMissing/sm-r800-wearos-tools/releases/tag/v0.2.0) include the tested ARM32 executable and instructions for using it with an existing privileged port-administration session.

This input helper was adapted from the SM-R800 port. On the awake watch, a short press of the upper button opens Recents and a hold opens the configured Assistant activity. The lower button provides Home and the power menu, with the existing Assistant double press. The helper forwards bezel events and handles waking the display. [Upstream source](https://github.com/Depth118/galaxy-watch-wearos)

Compile `r800keys-pixel.c` with the Android NDK for the port’s 32-bit ARM userspace. The helper needs access to the physical input devices and `/dev/uinput` and takes exclusive control of some inputs while running. Make it available for manual testing with a second way to control or reboot the watch before integrating it into the port’s startup helper. The [upstream license](UPSTREAM-LICENSE) accompanies the adapted source.

On Windows, set `ANDROID_NDK_HOME` to your NDK directory and run the following from the repository root.

```powershell
New-Item -ItemType Directory -Force .\button-mapping\build | Out-Null
& "$env:ANDROID_NDK_HOME\toolchains\llvm\prebuilt\windows-x86_64\bin\clang.exe" --target=armv7a-linux-androideabi30 -O2 -Wall .\button-mapping\r800keys-pixel.c -o .\button-mapping\build\r800keys-pixel
```
