package io.github.emotionchipmissing.r800.controls;

import android.content.Context;
import android.bluetooth.BluetoothAdapter;
import android.net.wifi.WifiManager;
import android.location.LocationManager;
import android.provider.Settings;
import android.os.Handler;
import android.os.Looper;
import android.widget.Toast;
import androidx.wear.tiles.TileService;

final class Controls {
    static final int BLUE = 0xff89b4fa, DARK = 0xff242a34;
    static final String[][] ROWS = {{"aod", "wifi"}, {"bt", "volume"}, {"location"}, {"adb", "wireless_adb"}};

    private static String globalKey(String key) {
        switch (key) {
            case "aod": return "ambient_enabled";
            case "adb": return Settings.Global.ADB_ENABLED;
            default: return null;
        }
    }

    static boolean enabled(Context c, String key) {
        String setting = globalKey(key);
        if (setting != null) return Settings.Global.getInt(c.getContentResolver(), setting, 0) == 1;
        if (key.equals("wireless_adb")) {
            return Settings.Global.getInt(c.getContentResolver(), "adb_wifi_enabled", 0) == 1;
        }
        if (key.equals("wifi")) {
            String policy = Settings.System.getString(c.getContentResolver(), "clockwork_wifi_setting");
            if (policy != null && !policy.isEmpty()) return policy.equals("on");
            WifiManager wifi = (WifiManager)c.getApplicationContext().getSystemService(Context.WIFI_SERVICE);
            return wifi.isWifiEnabled();
        }
        if (key.equals("location")) return ((LocationManager)c.getSystemService(Context.LOCATION_SERVICE)).isLocationEnabled();
        BluetoothAdapter b = BluetoothAdapter.getDefaultAdapter();
        return b != null && b.isEnabled();
    }
    static String label(String key) {
        switch (key) {
            case "aod": return "AOD";
            case "wifi": return "Wi-Fi";
            case "bt": return "Bluetooth";
            case "location": return "Location";
            case "adb": return "ADB debug";
            case "wireless_adb": return "Dev options";
            case "volume": return "Volume";
            default: throw new IllegalArgumentException("Unknown control: " + key);
        }
    }

    static boolean isToggle(String key) {
        return globalKey(key) != null || key.equals("bt") || key.equals("location");
    }

    static String subtitle(String key, boolean on) {
        switch (key) {
            case "volume": return "Open";
            case "wifi": return "Settings";
            case "wireless_adb": return "Wi-Fi debug";
            default: return on ? "On" : "Off";
        }
    }

    static String description(String key, boolean on) {
        if (key.equals("volume")) return "Volume, open settings";
        if (key.equals("wifi")) return "Wi-Fi, open settings, " + (on ? "on" : "off");
        if (key.equals("wireless_adb")) {
            return "Open Developer options, Wireless debugging is " + (on ? "on" : "off");
        }
        String name = key.equals("adb") ? "ADB debugging" : label(key);
        return name + (on ? ", on" : ", off");
    }
    static void toggle(Context c, String key) {
        try {
            boolean on = !enabled(c, key), ok;
            String setting = globalKey(key);
            if (setting != null) {
                ok = Settings.Global.putInt(c.getContentResolver(), setting, on ? 1 : 0);
            } else if (key.equals("bt")) {
                BluetoothAdapter b = BluetoothAdapter.getDefaultAdapter();
                ok = b != null && (on ? b.enable() : b.disable());
            } else if (key.equals("location")) {
                ok = Settings.Secure.putInt(c.getContentResolver(), Settings.Secure.LOCATION_MODE,
                    on ? Settings.Secure.LOCATION_MODE_HIGH_ACCURACY : Settings.Secure.LOCATION_MODE_OFF);
            } else return;
            if (!ok) Toast.makeText(c, "Could not change " + label(key), Toast.LENGTH_SHORT).show();
        } catch (RuntimeException e) {
            Toast.makeText(c, "Could not change " + label(key), Toast.LENGTH_SHORT).show();
            android.util.Log.e("WatchControls", "Toggle failed: " + key, e);
        }
        refresh(c);
        // One settling update per tap; no polling or persistent background service.
        final Context app = c.getApplicationContext();
        new Handler(Looper.getMainLooper()).postDelayed(new Runnable() {
            public void run() { refresh(app); }
        }, 2500);
    }
    static void refresh(Context c) {
        TileService.getUpdater(c.getApplicationContext()).requestUpdate(ControlsTile.class);
    }
}
