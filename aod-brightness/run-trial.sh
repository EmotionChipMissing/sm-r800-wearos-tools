#!/system/bin/sh
set -eu
umask 077

trial_seconds=${1:?Provide a trial duration in seconds}
work_dir=/data/local/tmp/r800-adaptive-aod-public
lock="$work_dir/running"
marker="$work_dir/brightness-active"
export CLASSPATH="$work_dir/adaptive-aod.jar"

mkdir "$lock"
cleanup() {
    app_process /system/bin io.github.emotionchipmissing.r800.aod.AdaptiveAod clear "$marker"
    rm -f "$lock/pid"
    rmdir "$lock"
}
trap cleanup EXIT

app_process /system/bin io.github.emotionchipmissing.r800.aod.AdaptiveAod "$marker" "$trial_seconds" &
child=$!
trap 'kill -TERM "$child" 2>/dev/null || true; wait "$child" || true; exit' HUP INT TERM
printf '%s\n' "$child" > "$lock/pid"
wait "$child"
