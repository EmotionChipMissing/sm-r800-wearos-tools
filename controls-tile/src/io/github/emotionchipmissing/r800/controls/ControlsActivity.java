package io.github.emotionchipmissing.r800.controls;

import android.app.Activity;
import android.os.Bundle;
import android.os.Handler;
import android.content.Intent;
import android.graphics.Color;
import android.graphics.drawable.GradientDrawable;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;
import java.util.LinkedHashMap;
import java.util.Map;

public final class ControlsActivity extends Activity {
    private final Map<String, Button> buttons = new LinkedHashMap<>();
    private int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL); root.setGravity(Gravity.CENTER);
        root.setBackgroundColor(0xff080b10);
        for (String[] keys : Controls.ROWS) {
            LinearLayout line = new LinearLayout(this); line.setGravity(Gravity.CENTER);
            LinearLayout.LayoutParams rowParams = new LinearLayout.LayoutParams(-2, -2);
            if (!buttons.isEmpty()) rowParams.topMargin = dp(4);
            root.addView(line, rowParams);
            for (final String key : keys) {
                Button b = new Button(this);
                buttons.put(key, b);
                b.setAllCaps(false); b.setTextSize(11); b.setPadding(0,0,0,0); b.setMinWidth(0); b.setMinHeight(0);
                LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(dp(keys.length == 1 ? 108 : 64), dp(38));
                p.setMargins(dp(3),0,dp(3),0); line.addView(b,p);
                b.setOnClickListener(new View.OnClickListener() {
                    public void onClick(View v) {
                        if (Controls.isToggle(key)) Controls.toggle(ControlsActivity.this, key);
                        else startActivity(new Intent(ControlsActivity.this, VolumeActivity.class)
                            .putExtra(VolumeActivity.EXTRA_SCREEN, key));
                        render(); new Handler().postDelayed(new Runnable() {
                            public void run() { render(); }
                        }, 2800);
                    }
                });
            }
        }
        setContentView(root); render();
    }
    @Override protected void onResume() { super.onResume(); render(); Controls.refresh(this); }
    private void render() {
        for (Map.Entry<String, Button> entry : buttons.entrySet()) {
            String key = entry.getKey();
            Button button = entry.getValue();
            boolean volume = key.equals("volume");
            boolean on = volume || Controls.enabled(this, key);
            button.setText(Controls.label(key) + "\n" + Controls.subtitle(key, on));
            button.setContentDescription(Controls.description(key, on));
            button.setTextColor(on ? 0xff101722 : Color.WHITE);
            GradientDrawable bg = new GradientDrawable(); bg.setColor(on ? Controls.BLUE : Controls.DARK); bg.setCornerRadius(dp(17));
            button.setBackground(bg);
        }
    }
}
