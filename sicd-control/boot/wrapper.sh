#!/bin/sh
B=/data/r800dev/bin/busybox
original=/data/r800dev/start.sh
trial=/data/r800dev/android/aod-clock-trial
runtime=/data/r800dev/.aod-clock-runtime
if [ -f "$trial/enabled" ] || $B mv -f "$trial/pending" "$trial/used" 2>/dev/null; then
    if $B mkdir -p -m 700 "$runtime" &&
       $B cp "$trial/start.sh" "$runtime/start.sh" &&
       $B cp "$trial/services.jar" "$runtime/services.jar" &&
       $B chmod 755 "$runtime" &&
       $B chmod 644 "$runtime/start.sh" "$runtime/services.jar" &&
       [ "$($B sha256sum "$runtime/start.sh" | $B cut -d ' ' -f1)" = d9dbe1aaeb4923251c1428cd144db09edf09f94f13216086510cfcf73cf57d41 ] &&
       [ "$($B sha256sum "$runtime/services.jar" | $B cut -d ' ' -f1)" = 588ce8c87ad1d5a2b61cf2798e6cfaaacb855c6b51b3923bee73a6556f406714 ]; then
        S=/data/r800dev/android/bt-sicd-switch
        if [ -f "$S/enabled" ] && [ ! -L "$S/enabled" ] &&
       $B cp "$S/start.sh" "$runtime/power-start.sh" &&
           [ "$($B sha256sum "$runtime/power-start.sh" | $B cut -d ' ' -f1)" = @START_HASH@ ]; then
            exec "$B" sh "$runtime/power-start.sh"
        fi
        exec "$B" sh "$runtime/start.sh"
    fi
fi
exec "$B" sh "$original"
