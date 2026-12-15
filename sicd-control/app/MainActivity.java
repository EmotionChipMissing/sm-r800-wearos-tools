package io.github.emotionchipmissing.r800.sicd;

import android.app.Activity;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.util.DisplayMetrics;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.io.BufferedReader;
import java.io.File;
import java.io.FileReader;
import java.io.IOException;

public final class MainActivity extends Activity {
    private static final int MINT = 0xff91f2cd;
    private static final int SOFT = 0xffbecbcc;
    private static final int WHITE = 0xfff1f8f7;
    private float scale;
    private File marker;
    private TextView current, next, hint;
    private Button change;

    private int px(int value) { return Math.round(value * scale); }

    private TextView line(LinearLayout parent, int size, int height, int color, String text) {
        TextView view = new TextView(this);
        view.setTextSize(TypedValue.COMPLEX_UNIT_PX, px(size));
        view.setGravity(Gravity.CENTER);
        view.setTextColor(color);
        view.setText(text);
        view.setIncludeFontPadding(false);
        parent.addView(view, new LinearLayout.LayoutParams(-1, px(height)));
        return view;
    }

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        DisplayMetrics dm = getResources().getDisplayMetrics();
        scale = Math.min(dm.widthPixels, dm.heightPixels) / 360f;
        marker = new File(createDeviceProtectedStorageContext().getFilesDir(), "sicd-off");
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setGravity(Gravity.CENTER);
        root.setBackgroundColor(0xff020808);
        line(root, 21, 33, MINT, "SICD Control").setTypeface(Typeface.DEFAULT_BOLD);
        current = line(root, 31, 51, WHITE, "");
        current.setTypeface(Typeface.DEFAULT_BOLD);
        next = line(root, 20, 33, SOFT, "");
        change = new Button(this);
        change.setPadding(0, 0, 0, 0);
        change.setAllCaps(false);
        change.setTextColor(0xff08221b);
        change.setTextSize(TypedValue.COMPLEX_UNIT_PX, px(22));
        change.setTypeface(Typeface.DEFAULT_BOLD);
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(MINT);
        bg.setCornerRadius(px(38));
        change.setBackground(bg);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(px(242), px(72));
        lp.topMargin = px(15);
        lp.bottomMargin = px(10);
        root.addView(change, lp);
        hint = line(root, 17, 26, SOFT, "");
        change.setOnClickListener(new View.OnClickListener() {
            @Override public void onClick(View v) { switchPreference(); }
        });
        setContentView(root);
    }

    private void switchPreference() {
        try {
            boolean before = marker.exists();
            boolean ok = before ? marker.delete() : marker.createNewFile();
            if (!ok || before == marker.exists()) throw new IOException("marker");
            render();
        } catch (IOException | SecurityException ex) {
            render();
            hint.setText("Could not save");
        }
    }

    private String readMode() {
        try (BufferedReader r = new BufferedReader(new FileReader("/sys/power/cpupm/sicd"))) {
            String s = r.readLine();
            if ("enabled".equals(s)) return "on";
            if ("disabled".equals(s)) return "off";
        } catch (IOException | SecurityException ignored) {}
        return "unknown";
    }

    private void render() {
        boolean off = marker.isFile();
        String live = readMode();
        String choice = off ? "off" : "on";
        current.setText("unknown".equals(live) ? "State unavailable" : "SICD is " + live);
        next.setText("After restart  \u00b7  " + choice);
        change.setText(off ? "Restore SICD" : "Disable SICD");
        hint.setText(choice.equals(live) ? (off ? "Saved for each boot" : "Default power mode") : "Restart to apply");
    }
    @Override public void onResume() { super.onResume(); render(); }
}
