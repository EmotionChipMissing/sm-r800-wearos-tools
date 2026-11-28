package io.github.emotionchipmissing.r800.controls;

import android.content.SharedPreferences;
import androidx.wear.tiles.*;
import androidx.wear.tiles.LayoutElementBuilders.*;
import androidx.wear.tiles.ModifiersBuilders.*;
import androidx.wear.tiles.ActionBuilders.*;
import com.google.common.util.concurrent.ListenableFuture;
import java.util.*;
import java.util.concurrent.*;
import static androidx.wear.tiles.DimensionBuilders.*;
import static androidx.wear.tiles.ColorBuilders.argb;
import static androidx.wear.tiles.LayoutElementBuilders.*;

public final class ControlsTile extends TileService {
    private static final Object LOCK = new Object();
    @Override protected ListenableFuture<TileBuilders.Tile> onTileRequest(RequestBuilders.TileRequest request) {
        String click = request.getState() == null ? "" : request.getState().getLastClickableId();
        if (click != null && click.contains(":")) {
            String key = click.substring(0,click.indexOf(':'));
            if (Controls.isToggle(key)) synchronized (LOCK) {
                SharedPreferences p = getSharedPreferences("clicks", MODE_PRIVATE);
                Set<String> used = new LinkedHashSet<>(p.getStringSet("used", Collections.emptySet()));
                if (used.add(click)) {
                    while (used.size() > 100) used.remove(used.iterator().next());
                    if (p.edit().putStringSet("used", used).commit()) Controls.toggle(this,key);
                }
            }
        }
        Column.Builder body = new Column.Builder().setHorizontalAlignment(HORIZONTAL_ALIGN_CENTER);
        for (int i = 0; i < Controls.ROWS.length; i++) {
            if (i > 0) body.addContent(new Spacer.Builder().setHeight(dp(4)).build());
            String[] keys = Controls.ROWS[i];
            body.addContent(keys.length == 1 ? button(keys[0]) : row(keys[0], keys[1]));
        }
        Box root = new Box.Builder().setWidth(expand()).setHeight(expand())
            .setModifiers(new Modifiers.Builder().setBackground(new Background.Builder().setColor(argb(0xff080b10)).build()).build())
            .setHorizontalAlignment(HORIZONTAL_ALIGN_CENTER).setVerticalAlignment(VERTICAL_ALIGN_CENTER).addContent(body.build()).build();
        return new Ready<>(new TileBuilders.Tile.Builder().setResourcesVersion("2")
            .setFreshnessIntervalMillis(3600000)
            .setTimeline(TimelineBuilders.Timeline.fromLayoutElement(root)).build());
    }
    private Row row(String left, String right) {
        return new Row.Builder().setVerticalAlignment(VERTICAL_ALIGN_CENTER).addContent(button(left))
            .addContent(new Spacer.Builder().setWidth(dp(6)).build()).addContent(button(right)).build();
    }
    private Box button(String key) {
        boolean volume = key.equals("volume"), on = volume || Controls.enabled(this,key);
        int color = on ? 0xff101722 : 0xffeeeeee;
        Action action = Controls.isToggle(key) ? new LoadAction.Builder().build()
            : new LaunchAction.Builder().setAndroidActivity(new AndroidActivity.Builder()
                .setPackageName(getPackageName()).setClassName(VolumeActivity.class.getName())
                .addKeyToExtraMapping(VolumeActivity.EXTRA_SCREEN, new AndroidStringExtra.Builder()
                    .setValue(key).build()).build()).build();
        return new Box.Builder().setWidth(dp(key.equals("location") ? 108 : 64)).setHeight(dp(38))
            .setHorizontalAlignment(HORIZONTAL_ALIGN_CENTER).setVerticalAlignment(VERTICAL_ALIGN_CENTER)
            .setModifiers(new Modifiers.Builder()
                .setBackground(new Background.Builder().setColor(argb(on ? Controls.BLUE : Controls.DARK))
                    .setCorner(new Corner.Builder().setRadius(dp(17)).build()).build())
                .setSemantics(new Semantics.Builder().setContentDescription(Controls.description(key, on)).build())
                .setClickable(new Clickable.Builder().setId(key+":"+UUID.randomUUID()).setOnClick(action).build()).build())
            .addContent(new Column.Builder().setHorizontalAlignment(HORIZONTAL_ALIGN_CENTER)
                .addContent(text(Controls.label(key), 11, color))
                .addContent(text(Controls.subtitle(key, on), 12, color)).build()).build();
    }
    private Text text(String value, int size, int color) {
        return new Text.Builder().setText(value).setFontStyle(new FontStyle.Builder().setSize(sp(size)).setColor(argb(color)).build()).build();
    }
    @Override protected ListenableFuture<ResourceBuilders.Resources> onResourcesRequest(RequestBuilders.ResourcesRequest r) {
        return new Ready<>(new ResourceBuilders.Resources.Builder().setVersion("2").build());
    }
    @Override protected void onTileEnterEvent(EventBuilders.TileEnterEvent e) { Controls.refresh(this); }
    static final class Ready<T> implements ListenableFuture<T> {
        final T value; Ready(T value) { this.value=value; }
        public void addListener(Runnable r, Executor e) { e.execute(r); }
        public boolean cancel(boolean mayInterrupt) { return false; }
        public boolean isCancelled() { return false; }
        public boolean isDone() { return true; }
        public T get() { return value; }
        public T get(long time, TimeUnit unit) { return value; }
    }
}
