P=/data/r800dev/android/power-helpers-v1
Q=/tmp/r800-power
$B grep -Eq 'bootmode=wireless-|charging-mode' /proc/cmdline
if [ "$?" = 1 ] && [ ! -e /data/r800dev/android/DEV ] &&
   { [ -f "$P/keep" ] || { [ -f "$P/once" ] && $B mv -f "$P/once" "$P/used"; }; } &&
   $B cp "$P/start.sh" "$Q" && [ "$($B sha256sum "$Q" | $B cut -d ' ' -f1)" = @START@ ]; then
    exec "$B" sh "$Q"
fi
