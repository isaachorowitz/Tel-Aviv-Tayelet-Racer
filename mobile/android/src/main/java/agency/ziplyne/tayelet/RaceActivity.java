package agency.ziplyne.tayelet;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.view.View;
import android.view.InputDevice;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.hardware.input.InputManager;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.webkit.JavascriptInterface;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Toast;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import org.json.JSONObject;

public final class RaceActivity extends Activity implements InputManager.InputDeviceListener {
    private static final String ORIGIN = "https://quick.invalid/";
    private WebView game;
    private boolean ready;
    private String pending;
    private int buttons;
    private int hatButtons;
    private boolean sharing;
    private float steer;
    private int controller = -1;

    private void sendPad(int device) {
        controller = device;
        if (ready && active && hasWindowFocus() && !sharing)
            game.evaluateJavascript("window.quickPad(" + steer + "," +
                (device == -1 ? -1 : buttons | hatButtons) + ")", null);
    }

    @Override public boolean dispatchGenericMotionEvent(MotionEvent event) {
        if (!event.isFromSource(InputDevice.SOURCE_JOYSTICK)) return super.dispatchGenericMotionEvent(event);
        if (!active || !hasWindowFocus() || sharing) return true;
        float x = event.getAxisValue(MotionEvent.AXIS_X);
        float hat = event.getAxisValue(MotionEvent.AXIS_HAT_X);
        float y = event.getAxisValue(MotionEvent.AXIS_HAT_Y);
        steer = Math.round(x * 64) / 64f;
        hatButtons = (hat < 0 ? 1 << 14 : hat > 0 ? 1 << 15 : 0)
                | (y < 0 ? 1 << 12 : y > 0 ? 1 << 13 : 0);
        sendPad(event.getDeviceId());
        return true;
    }

    @Override public boolean dispatchKeyEvent(KeyEvent event) {
        if (!event.isFromSource(InputDevice.SOURCE_GAMEPAD) && !event.isFromSource(InputDevice.SOURCE_DPAD))
            return super.dispatchKeyEvent(event);
        int key = switch (event.getKeyCode()) {
            case KeyEvent.KEYCODE_BUTTON_A -> 0;
            case KeyEvent.KEYCODE_BUTTON_B -> 1;
            case KeyEvent.KEYCODE_BUTTON_X -> 2;
            case KeyEvent.KEYCODE_BUTTON_R1 -> 5;
            case KeyEvent.KEYCODE_BUTTON_START -> 9;
            case KeyEvent.KEYCODE_DPAD_UP -> 12;
            case KeyEvent.KEYCODE_DPAD_DOWN -> 13;
            case KeyEvent.KEYCODE_DPAD_LEFT -> 14;
            case KeyEvent.KEYCODE_DPAD_RIGHT -> 15;
            default -> -1;
        };
        if (key == -1) return super.dispatchKeyEvent(event);
        if (!active || !hasWindowFocus() || sharing || event.getRepeatCount() > 0) return true;
        if (event.getAction() == KeyEvent.ACTION_DOWN) buttons |= 1 << key;
        else buttons &= ~(1 << key);
        sendPad(event.getDeviceId());
        return true;
    }
    @Override public void onInputDeviceAdded(int id) {}
    @Override public void onInputDeviceChanged(int id) {}
    @Override public void onInputDeviceRemoved(int id) {
        if (id == controller) { steer = 0; buttons = hatButtons = 0; sendPad(-1); }
    }

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        game = new WebView(this);
        setContentView(game);
        game.setBackgroundColor(0xff092d3e);
        game.setOverScrollMode(View.OVER_SCROLL_NEVER);
        game.setOnApplyWindowInsetsListener((view, insets) -> {
            if (Build.VERSION.SDK_INT >= 30) {
                var safe = insets.getInsets(WindowInsets.Type.displayCutout() | WindowInsets.Type.systemBars());
                view.setPadding(safe.left, safe.top, safe.right, safe.bottom);
            }
            return insets;
        });
        WebSettings settings = game.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setDomStorageEnabled(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        game.addJavascriptInterface(new LocalRace(), "QuickAndroid");
        game.setWebViewClient(new WebViewClient() {
            @Override public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest req) {
                Uri url = req.getUrl();
                String path = url.getPath();
                if (url.toString().startsWith(ORIGIN) && path != null &&
                        path.matches("/(racers/)?[a-zA-Z0-9_-]+[.](js|css|html|png|webp|woff2)")) {
                    String type = switch (path.substring(path.lastIndexOf('.') + 1)) {
                        case "js" -> "application/javascript";
                        case "css" -> "text/css";
                        case "png" -> "image/png";
                        case "webp" -> "image/webp";
                        case "woff2" -> "font/woff2";
                        default -> "text/html";
                    };
                    try {
                        return new WebResourceResponse(type, null, getAssets().open(path.substring(1)));
                    } catch (IOException ignored) {}
                }
                return new WebResourceResponse("text/plain", "UTF-8", 404, "Missing", null,
                        new ByteArrayInputStream(new byte[0]));
            }
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest req) {
                String url = req.getUrl().toString();
                if (req.isForMainFrame() && req.hasGesture() &&
                        (url.equals("https://tayelet.ziplyne.agency/club/") ||
                         url.equals("https://tayelet.ziplyne.agency/play/"))) {
                    try {
                        startActivity(new Intent(Intent.ACTION_VIEW, req.getUrl()));
                    } catch (ActivityNotFoundException e) {
                        Toast.makeText(RaceActivity.this, "No browser installed", Toast.LENGTH_SHORT).show();
                    }
                }
                return true;
            }
            @Override public void onPageFinished(WebView view, String url) {
                if (view != game) return;
                if (url.equals(ORIGIN + "index.html")) { ready = true; deliverLink(); }
            }
            @Override public boolean onRenderProcessGone(WebView view, RenderProcessGoneDetail detail) {
                if (view == game) {
                    releaseGame();
                    if (!isFinishing() && !isDestroyed()) {
                        // A deterministic renderer crash must not restart the app in a loop.
                        if (detail.didCrash()) finish();
                        else recreate();
                    }
                }
                return true;
            }
        });
        if (Build.VERSION.SDK_INT >= 33)
            getOnBackInvokedDispatcher().registerOnBackInvokedCallback(0, this::handleBack);
        if (state == null) acceptLink(getIntent());
        else pending = state.getString("pendingRace");
        game.loadUrl(ORIGIN + "index.html");
    }

    private volatile boolean active;
    private final class LocalRace {
        private long nextBeat;
        private boolean opened;
        @JavascriptInterface public synchronized void audience(String nonce, String state) {
            long now = android.os.SystemClock.elapsedRealtime();
            if (!active || now < nextBeat || nonce == null || !nonce.matches("[0-9a-f-]{36}")) return;
            nextBeat = now + 55000;
            var prefs = getPreferences(MODE_PRIVATE);
            String id = prefs.getString("audienceID", null);
            if (id == null) {
                id = java.util.UUID.randomUUID().toString().replace("-", "");
                prefs.edit().putString("audienceID", id).apply();
            }
            String body = "{\"id\":\"" + id + "\",\"os\":\"android\",\"s\":\"" +
                ("race".equals(state) ? "race" : "menu") + "\",\"e\":\"" + (opened ? "" : "open") + "\"}";
            opened = true;
            new Thread(() -> {
                java.net.HttpURLConnection c = null;
                String answer = "null";
                try {
                    c = (java.net.HttpURLConnection)new java.net.URL("https://tayelet.ziplyne.agency/api/beat").openConnection();
                    c.setConnectTimeout(3500);
                    c.setReadTimeout(4500);
                    c.setInstanceFollowRedirects(false);
                    c.setRequestMethod("POST");
                    c.setDoOutput(true);
                    c.setRequestProperty("Content-Type", "application/json");
                    try (var out = c.getOutputStream()) { out.write(body.getBytes(java.nio.charset.StandardCharsets.UTF_8)); }
                    if (c.getResponseCode() == 200) try (var stream = c.getInputStream()) {
                        byte[] bytes = new byte[513];
                        int n = 0, len;
                        while (n < bytes.length && (len = stream.read(bytes,n,bytes.length-n)) > 0) n += len;
                        if (n <= 512) {
                            JSONObject data = new JSONObject(new String(bytes,0,n,java.nio.charset.StandardCharsets.UTF_8));
                            JSONObject safe = new JSONObject();
                            for (String key : new String[]{"players","now","capped","next"}) {
                                Object v = data.opt(key);
                                if (v instanceof Number || v instanceof Boolean) safe.put(key,v);
                            }
                            answer = safe.toString();
                        }
                    }
                } catch (IOException | org.json.JSONException ignored) {
                    // The local race keeps working offline.
                } finally { if (c != null) c.disconnect(); }
                String script = "window.quickAudience?.(" + JSONObject.quote(nonce) + "," + answer + ")";
                runOnUiThread(() -> { if (game != null) game.evaluateJavascript(script,null); });
            }, "QuickAudience").start();
        }
        @JavascriptInterface public String load() {
            return getPreferences(MODE_PRIVATE).getString("driver", "{}");
        }
        @JavascriptInterface public void save(String data) {
            if (data == null || data.length() > 4096 ||
                    data.getBytes(java.nio.charset.StandardCharsets.UTF_8).length > 4096) return;
            try {
                JSONObject profile = new JSONObject(data);
                if (profile.optJSONObject("best") == null || !(profile.opt("xp") instanceof Number)) return;
                getPreferences(MODE_PRIVATE).edit().putString("driver", data).apply();
            } catch (org.json.JSONException ignored) {
                // Keep the last readable profile.
            }
        }
        @JavascriptInterface public void share(String message) {
            if (message == null || message.length() > 512 ||
                    message.getBytes(java.nio.charset.StandardCharsets.UTF_8).length > 512) return;
            runOnUiThread(() -> {
                if (!active || sharing || isFinishing() || game == null || !hasWindowFocus()) return;
                sharing = true;
                stopInput();
                try {
                    startActivity(Intent.createChooser(new Intent(Intent.ACTION_SEND)
                        .setType("text/plain").putExtra(Intent.EXTRA_TEXT, message), "Share Race"));
                } catch (ActivityNotFoundException | SecurityException e) {
                    sharing = false;
                    Toast.makeText(RaceActivity.this, "Can’t open sharing", Toast.LENGTH_SHORT).show();
                }
            });
        }
    }

    private void acceptLink(Intent intent) {
        Uri uri = intent.getData();
        if (!Intent.ACTION_VIEW.equals(intent.getAction()) || uri == null ||
                !"tayelet".equals(uri.getScheme()) || !"quick".equals(uri.getEncodedAuthority()) ||
                !("".equals(uri.getEncodedPath()) || "/".equals(uri.getEncodedPath()))) return;
        String query = uri.getEncodedQuery();
        if (query == null || query.length() > 128) return;
        pending = query;
        deliverLink();
    }
    private void deliverLink() {
        if (active && ready && pending != null) {
            game.evaluateJavascript("""
                ((query) => {
                    const p = new URLSearchParams(query);
                    const valid = (v, n) => /^[0-9]{1,2}$/.test(v) && Number(v) < n;
                    if (valid(p.get('course'), courses.length) || valid(p.get('ride') ?? p.get('racer'), rides.length))
                        window.quickLink(query);
                })(""" + JSONObject.quote(pending) + ")", null);
            pending = null;
        }
    }
    @Override protected void onSaveInstanceState(Bundle state) {
        super.onSaveInstanceState(state);
        if (pending != null) state.putString("pendingRace", pending);
    }
    @Override protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        acceptLink(intent);
    }
    private void handleBack() {
        if (game == null || !active || sharing) return;
        game.evaluateJavascript("window.quickBack?.()", handled -> {
            if (!"true".equals(handled)) finish();
        });
    }
    @Override public void onBackPressed() { handleBack(); }
    private void stopInput() {
        controller = -1;
        buttons = hatButtons = 0;
        steer = 0;
        if (ready) game.evaluateJavascript("window.quickPause?.()", null);
    }
    @Override public void onWindowFocusChanged(boolean focused) {
        super.onWindowFocusChanged(focused);
        if (!focused) stopInput();
        else sharing = false;
    }
    @Override protected void onPause() {
        getSystemService(InputManager.class).unregisterInputDeviceListener(this);
        active = false;
        stopInput();
        if (game != null) game.onPause();
        super.onPause();
    }
    @Override protected void onResume() {
        super.onResume();
        if (game == null) return;
        getSystemService(InputManager.class).registerInputDeviceListener(this, null);
        active = true;
        game.onResume();
        deliverLink();
        if (Build.VERSION.SDK_INT >= 30) {
            WindowInsetsController controller = getWindow().getInsetsController();
            if (controller != null) {
                controller.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
                controller.hide(WindowInsets.Type.systemBars());
            }
        } else {
            game.setSystemUiVisibility(View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                    | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY);
        }
    }
    private void releaseGame() {
        active = ready = false;
        if (game == null) return;
        if (game.getParent() instanceof android.view.ViewGroup parent) parent.removeView(game);
        game.removeJavascriptInterface("QuickAndroid");
        game.destroy();
        game = null;
    }
    @Override protected void onDestroy() {
        releaseGame();
        super.onDestroy();
    }
}
