    # A verified in-memory bind for Android only. No replacement of the original file.
    T=/data/r800dev/android/bt-sicd-switch
    FILE=/data/r800dev/.aod-clock-runtime/sicd-control-helper.sh
    TARGET=/newroot/oem/r800dev/android-helper.sh
    if [ -z "$WDM" ] && [ ! -e /data/r800dev/android/DEV ] &&
       [ -f "$T/helper.sh" ] && [ ! -L "$T/helper.sh" ] &&
       [ "$($B sha256sum "$TARGET" | $B cut -d ' ' -f1)" = 323690a949c2985fe0b3a715a8881c5a03a99720f83bd34ac5a3d7de33fd8c96 ] &&
       $B cp "$T/helper.sh" "$FILE" &&
       $B chmod 644 "$FILE" &&
       [ "$($B sha256sum "$FILE" | $B cut -d ' ' -f1)" = @HELPER_HASH@ ]; then
        mount --bind "$FILE" "$TARGET" && log "android: SICD preference support"
    fi
