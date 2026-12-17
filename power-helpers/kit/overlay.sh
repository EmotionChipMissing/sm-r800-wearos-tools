# Both original paths remain on disk. Use fresh copies in the initial ramdisk.
    (
        [ -z "$WDM" ] && [ ! -e /data/r800dev/android/DEV ] || exit 0
        src=/data/r800dev/android/power-helpers-v1
        root=/newroot/oem/r800dev
        same() {
            [ -f "$1" ] && [ ! -L "$1" ] &&
                [ "$($B sha256sum "$1" | $B cut -d ' ' -f1)" = "$2" ]
        }
        same "$root/android-helper.sh" @BASE@ && same "$root/dockrot.sh" @DOCKBASE@ &&
        [ ! -L "$src" ] && [ ! -L "$src/helper.sh" ] && [ ! -L "$src/dockrot.sh" ] &&
        $B cp "$src/helper.sh" /tmp/r800-quiet &&
        $B cp "$src/dockrot.sh" /tmp/r800-rotation &&
        $B chmod 644 /tmp/r800-quiet /tmp/r800-rotation &&
        same /tmp/r800-quiet @HELPER@ && same /tmp/r800-rotation @DOCK@ || exit 0
        mount --bind /tmp/r800-rotation "$root/dockrot.sh" || exit 0
        if ! mount --bind /tmp/r800-quiet "$root/android-helper.sh"; then
            $B umount "$root/dockrot.sh"
            exit 0
        fi
        log "android: SM-R800 power helpers active"
    ) || :
