    # SM-R800 normal Android boots only. Absence of the private, empty
    # preference file leaves the kernel default intact. Never execute it.
    (
        umask 022
        flag=/data/user_de/0/io.github.emotionchipmissing.r800.sicd/files/sicd-off
        node=/sys/power/cpupm/sicd
        boot=$($B cat /proc/sys/kernel/random/boot_id) || exit 1
        echo "boot=$boot"
        [ "$(/system/bin/getprop sys.boot_completed)" = 1 ] || { echo boot_incomplete; exit 0; }
        [ ! -e /oem/r800dev/android/DEV ] || { echo maintenance; exit 0; }
        [ -f /oem/r800dev/android/bt-sicd-switch/enabled ] || { echo inactive; exit 0; }
        before=$($B cat "$node") || exit 1
        echo "before=$before"
        [ "$before" = enabled ] || { echo unexpected_initial_state; exit 0; }
        if [ -f "$flag" ] && [ ! -L "$flag" ] && [ ! -s "$flag" ]; then
            echo request=off
            printf '0\n' > "$node" || { echo write_failed; exit 1; }
        else
            echo request=default
        fi
        echo "after=$($B cat "$node")"
    ) > /oem/r800dev/.aod-clock-runtime/sicd-mode.log 2>/dev/null || true
