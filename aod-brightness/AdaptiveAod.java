package io.github.emotionchipmissing.r800.aod;

import android.app.AlarmManager;
import android.content.Context;
import android.hardware.Sensor;
import android.hardware.SensorEvent;
import android.hardware.SensorEventListener;
import android.hardware.SensorManager;
import android.hardware.display.DisplayManager;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.PowerManager;
import android.os.SystemClock;
import android.view.Display;

import java.io.BufferedReader;
import java.io.File;
import java.io.IOException;
import java.io.InputStreamReader;
import java.lang.reflect.Method;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.TimeUnit;

/** A normal-boot shell trial. Aligns non-wakeup alarms with AOD clock ticks. */
public final class AdaptiveAod implements SensorEventListener, DisplayManager.DisplayListener {
    private static final long MINUTE_MS = 60_000;
    private static final long SAMPLE_INTERVAL_MS = 58_000;
    private static final long SAMPLE_TIMEOUT_MS = 450;
    private static final long MAX_SAMPLE_AGE_MS = 1_000;
    private static final int LIGHT_PERIOD_US = 200_000;
    private static final float BRIGHTEN_LUX = 1_500;
    private static final float DIM_LUX = 900;
    private static final int DIM_LEVEL = 32;
    private static final int BRIGHT_LEVEL = 112;

    private final Handler handler;
    private final SensorManager sensors;
    private final Sensor light;
    private final DisplayManager displays;
    private final PowerManager power;
    private final AlarmManager alarms;
    private final BrightnessControl brightness;
    private final File overrideMarker;
    private final long deadline;
    private final Runnable sampleTimeout = () -> {
        stopSampling();
        log("SAMPLE_TIMEOUT");
    };
    private final AlarmManager.OnAlarmListener tick = this::onTick;

    private long nextSample;
    private long sampleStarted;
    private long scheduled;
    private boolean sampling;
    private int appliedLevel;

    private AdaptiveAod(Context context, File overrideMarker, int trialSeconds) throws Exception {
        this.overrideMarker = overrideMarker;
        handler = new Handler(Looper.getMainLooper());
        sensors = context.getSystemService(SensorManager.class);
        light = sensors.getDefaultSensor(Sensor.TYPE_LIGHT, false);
        if (light == null || light.isWakeUpSensor()) {
            throw new IllegalStateException("No non-wakeup light sensor");
        }
        displays = context.getSystemService(DisplayManager.class);
        power = context.getSystemService(PowerManager.class);
        alarms = context.getSystemService(AlarmManager.class);
        brightness = new BrightnessControl();
        deadline = SystemClock.elapsedRealtime() + TimeUnit.SECONDS.toMillis(trialSeconds);
    }

    private void start() {
        displays.registerDisplayListener(this, handler);
        log("READY with one non-wakeup alarm and " + light.getName());
        checkDisplayState();
    }

    private boolean aodAllowsOverride() {
        Display display = displays.getDisplay(Display.DEFAULT_DISPLAY);
        int state = display == null ? Display.STATE_UNKNOWN : display.getState();
        return (state == Display.STATE_DOZE || state == Display.STATE_DOZE_SUSPEND)
                && !power.isInteractive() && !power.isPowerSaveMode();
    }

    private boolean settingsAllowOverride() {
        try {
            Map<String, String> global = readSettings("global", "ambient_enabled", "bedtime_mode", "theater_mode_on");
            return "1".equals(global.get("ambient_enabled"))
                    && !"1".equals(global.get("bedtime_mode"))
                    && !"1".equals(global.get("theater_mode_on"))
                    && "1".equals(readSettings("system", "screen_brightness_mode").get("screen_brightness_mode"));
        } catch (IOException | InterruptedException problem) {
            log("SETTINGS_READ_FAILED " + problem);
            return false;
        }
    }

    private static Map<String, String> readSettings(String namespace, String... names)
            throws IOException, InterruptedException {
        Process process = new ProcessBuilder("/system/bin/cmd", "settings", "list", namespace)
                .redirectErrorStream(true).start();
        List<String> requested = Arrays.asList(names);
        Map<String, String> settings = new HashMap<>();
        try (BufferedReader lines = new BufferedReader(new InputStreamReader(process.getInputStream()))) {
            String line;
            while ((line = lines.readLine()) != null) {
                int equals = line.indexOf('=');
                if (equals > 0 && requested.contains(line.substring(0, equals))) {
                    settings.put(line.substring(0, equals), line.substring(equals + 1));
                }
            }
        }
        if (process.waitFor() != 0) {
            throw new IOException("Settings command failed for " + namespace);
        }
        return settings;
    }

    private void checkDisplayState() {
        long now = SystemClock.elapsedRealtime();
        if (now >= deadline) {
            finish();
            return;
        }

        boolean dozing = aodAllowsOverride();
        if (!dozing) {
            stopSampling();
            clearBrightness();
        }
        long nextTick = now + MINUTE_MS - Math.floorMod(System.currentTimeMillis(), MINUTE_MS);
        long due = dozing ? Math.min(nextTick, deadline) : deadline;
        if (scheduled == 0 || Math.abs(due - scheduled) > 500) {
            alarms.cancel(tick);
            alarms.setExact(AlarmManager.ELAPSED_REALTIME, due, "r800-aod-sample", tick, handler);
            scheduled = due;
        }
    }

    private void onTick() {
        scheduled = 0;
        checkDisplayState();
        checkForSample();
    }

    private void checkForSample() {
        long now = SystemClock.elapsedRealtime();
        if (sampling || now < nextSample || !aodAllowsOverride()) {
            return;
        }
        nextSample = now + SAMPLE_INTERVAL_MS;
        if (!settingsAllowOverride()) {
            clearBrightness();
            return;
        }
        sampleStarted = SystemClock.elapsedRealtime();
        sampling = sensors.registerListener(this, light, LIGHT_PERIOD_US, handler);
        if (sampling) {
            handler.postDelayed(sampleTimeout, SAMPLE_TIMEOUT_MS);
        } else {
            log("SENSOR_REGISTRATION_FAILED");
        }
    }

    private void stopSampling() {
        if (sampling) {
            sampling = false;
            sensors.unregisterListener(this, light);
            handler.removeCallbacks(sampleTimeout);
        }
    }

    @Override public void onSensorChanged(SensorEvent event) {
        long now = SystemClock.elapsedRealtime();
        long eventTime = TimeUnit.NANOSECONDS.toMillis(event.timestamp);
        if (!sampling || eventTime < sampleStarted - 200) {
            return;
        }
        stopSampling();
        float lux = event.values[0];
        if (!Float.isFinite(lux) || lux < 0 || now - sampleStarted > MAX_SAMPLE_AGE_MS
                || !aodAllowsOverride()) {
            return;
        }
        int level = lux >= BRIGHTEN_LUX || (appliedLevel == BRIGHT_LEVEL && lux > DIM_LUX)
                ? BRIGHT_LEVEL : DIM_LEVEL;
        try {
            if (level != appliedLevel) {
                overrideMarker.createNewFile();
                brightness.set(level / 255f);
                appliedLevel = level;
            }
            log("SAMPLE lux=" + lux + " level=" + level + " elapsed_ms=" + (now - sampleStarted));
        } catch (Exception problem) {
            log("OVERRIDE_FAILED " + problem);
            finish();
        }
    }

    private void clearBrightness() {
        if (!overrideMarker.isFile()) {
            return;
        }
        try {
            brightness.set(Float.NaN);
            appliedLevel = 0;
            if (!overrideMarker.delete()) {
                log("MARKER_CLEANUP_FAILED");
            }
            log("CLEARED");
        } catch (Exception problem) {
            log("CLEAR_FAILED " + problem);
        }
    }

    private void finish() {
        alarms.cancel(tick);
        stopSampling();
        clearBrightness();
        displays.unregisterDisplayListener(this);
        log("STOPPED");
        System.exit(0);
    }

    @Override public void onDisplayChanged(int displayId) {
        if (displayId == Display.DEFAULT_DISPLAY) {
            checkDisplayState();
        }
    }

    @Override public void onDisplayAdded(int displayId) {}
    @Override public void onDisplayRemoved(int displayId) {}
    @Override public void onAccuracyChanged(Sensor sensor, int accuracy) {}

    private static void log(String message) {
        long suspended = SystemClock.elapsedRealtime() - SystemClock.uptimeMillis();
        System.out.println(System.currentTimeMillis() + " suspend_ms=" + suspended + " " + message);
    }

    public static void main(String[] args) throws Exception {
        if (args.length == 2 && "clear".equals(args[0])) {
            File marker = new File(args[1]);
            if (marker.isFile()) {
                new BrightnessControl().set(Float.NaN);
                if (!marker.delete()) {
                    throw new IllegalStateException("Unable to remove the override marker");
                }
                log("CLEARED_BY_SUPERVISOR");
            }
            return;
        }
        if (args.length != 2) {
            throw new IllegalArgumentException("Expected override marker path and trial seconds");
        }
        int seconds = Integer.parseInt(args[1]);
        if (seconds < 60 || seconds > 900) {
            throw new IllegalArgumentException("Trial must be between 60 and 900 seconds");
        }
        Looper.prepareMainLooper();
        Class<?> activityThread = Class.forName("android.app.ActivityThread");
        Object shellThread = activityThread.getMethod("systemMain").invoke(null);
        Context system = (Context) activityThread.getMethod("getSystemContext").invoke(shellThread);
        Context shell = system.createPackageContext("com.android.shell", 0);
        AdaptiveAod trial = new AdaptiveAod(shell, new File(args[0]), seconds);
        trial.start();
        Looper.loop();
    }

    private static final class BrightnessControl {
        private final Object display;
        private final Method setTemporaryBrightness;
        private final boolean withDisplayId;

        private BrightnessControl() throws Exception {
            Class<?> services = Class.forName("android.os.ServiceManager");
            IBinder binder = (IBinder) services.getMethod("getService", String.class).invoke(null, "display");
            Class<?> stub = Class.forName("android.hardware.display.IDisplayManager$Stub");
            display = stub.getMethod("asInterface", IBinder.class).invoke(null, binder);
            Class<?> type = Class.forName("android.hardware.display.IDisplayManager");
            Method method;
            boolean displayId;
            try {
                method = type.getMethod("setTemporaryBrightness", float.class);
                displayId = false;
            } catch (NoSuchMethodException absent) {
                method = type.getMethod("setTemporaryBrightness", int.class, float.class);
                displayId = true;
            }
            setTemporaryBrightness = method;
            withDisplayId = displayId;
        }

        private void set(float value) throws Exception {
            if (withDisplayId) {
                setTemporaryBrightness.invoke(display, Display.DEFAULT_DISPLAY, value);
            } else {
                setTemporaryBrightness.invoke(display, value);
            }
        }
    }
}
