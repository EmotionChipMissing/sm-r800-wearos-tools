package io.github.emotionchipmissing.r800.controls;
import android.app.Activity;
import android.os.Bundle;
import android.content.Intent;
import android.provider.Settings;
import android.widget.Toast;
public final class VolumeActivity extends Activity {
    static final String EXTRA_SCREEN = "io.github.emotionchipmissing.r800.controls.SETTINGS_SCREEN";
    private static final String LEGACY_WIFI = "io.github.emotionchipmissing.r800.controls.OPEN_WIFI_SETTINGS";

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        String screen = getIntent().getStringExtra(EXTRA_SCREEN);
        String action = Settings.ACTION_SOUND_SETTINGS;
        if ("wifi".equals(screen) || getIntent().getBooleanExtra(LEGACY_WIFI, false)) {
            action = Settings.ACTION_WIFI_SETTINGS;
        } else if ("wireless_adb".equals(screen)) {
            action = Settings.ACTION_APPLICATION_DEVELOPMENT_SETTINGS;
        }
        try { startActivity(new Intent(action).setPackage("com.google.android.apps.wearable.settings")); }
        catch (RuntimeException e) { Toast.makeText(this, "Settings unavailable", Toast.LENGTH_SHORT).show(); }
        finish();
    }
}
