package com.mohammadamin.alphaai60;

import android.app.Activity;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Bundle;
import android.text.InputFilter;
import android.view.Gravity;
import android.view.View;
import android.view.Window;
import android.view.inputmethod.EditorInfo;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class MainActivity extends Activity {
    private static final int BACKGROUND = Color.rgb(9, 13, 24);
    private static final int PANEL = Color.rgb(16, 22, 37);
    private static final int BOT_BUBBLE = Color.rgb(23, 31, 49);
    private static final int USER_BUBBLE = Color.rgb(25, 49, 85);
    private static final int TEXT = Color.rgb(237, 242, 255);
    private static final int MUTED = Color.rgb(153, 168, 192);
    private static final int ACCENT = Color.rgb(57, 121, 220);

    private final ExecutorService requests = Executors.newSingleThreadExecutor();
    private LinearLayout conversation;
    private ScrollView scroll;
    private EditText input;
    private Button sendButton;
    private TextView status;
    private boolean requestInProgress;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        Window window = getWindow();
        window.setStatusBarColor(BACKGROUND);
        window.setNavigationBarColor(BACKGROUND);
        window.getDecorView().setLayoutDirection(View.LAYOUT_DIRECTION_RTL);
        buildInterface();
        addMessage("سلام! من ALPHA AI 6.0 هستم. چطور می‌توانم کمکتان کنم؟", false, false);
        updateEndpointStatus();
    }

    private void buildInterface() {
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(BACKGROUND);

        LinearLayout header = new LinearLayout(this);
        header.setGravity(Gravity.CENTER_VERTICAL);
        header.setPadding(dp(20), dp(18), dp(20), dp(18));
        header.setBackgroundColor(PANEL);

        TextView icon = new TextView(this);
        icon.setText("⚡");
        icon.setTextSize(23);
        icon.setGravity(Gravity.CENTER);
        icon.setBackground(roundRect(Color.rgb(22, 43, 76), 14));
        header.addView(icon, new LinearLayout.LayoutParams(dp(46), dp(46)));

        LinearLayout brand = new LinearLayout(this);
        brand.setOrientation(LinearLayout.VERTICAL);
        brand.setPadding(dp(12), 0, 0, 0);
        TextView title = new TextView(this);
        title.setText("ALPHA AI 6.0");
        title.setTextColor(TEXT);
        title.setTextSize(17);
        title.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        brand.addView(title);
        status = new TextView(this);
        status.setText("دستیار هوشمند، دقیق و مستقل");
        status.setTextColor(MUTED);
        status.setTextSize(12);
        LinearLayout.LayoutParams statusParams = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        statusParams.topMargin = dp(4);
        brand.addView(status, statusParams);
        header.addView(brand, new LinearLayout.LayoutParams(
                0, LinearLayout.LayoutParams.WRAP_CONTENT, 1));
        root.addView(header);

        scroll = new ScrollView(this);
        scroll.setFillViewport(true);
        conversation = new LinearLayout(this);
        conversation.setOrientation(LinearLayout.VERTICAL);
        conversation.setPadding(dp(16), dp(20), dp(16), dp(20));
        scroll.addView(conversation, new ScrollView.LayoutParams(
                ScrollView.LayoutParams.MATCH_PARENT, ScrollView.LayoutParams.WRAP_CONTENT));
        root.addView(scroll, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, 0, 1));

        LinearLayout composer = new LinearLayout(this);
        composer.setGravity(Gravity.CENTER_VERTICAL);
        composer.setPadding(dp(12), dp(12), dp(12), dp(14));
        composer.setBackgroundColor(PANEL);
        input = new EditText(this);
        input.setSingleLine(true);
        input.setTextColor(TEXT);
        input.setHintTextColor(MUTED);
        input.setHint("پیامتان را بنویسید...");
        input.setTextSize(15);
        input.setPadding(dp(15), dp(11), dp(15), dp(11));
        input.setBackground(roundRect(Color.rgb(11, 17, 32), 14));
        input.setFilters(new InputFilter[]{new InputFilter.LengthFilter(10000)});
        input.setImeOptions(EditorInfo.IME_ACTION_SEND);
        input.setOnEditorActionListener((view, actionId, event) -> {
            if (actionId == EditorInfo.IME_ACTION_SEND) {
                submitMessage();
                return true;
            }
            return false;
        });
        composer.addView(input, new LinearLayout.LayoutParams(
                0, dp(52), 1));

        sendButton = new Button(this);
        sendButton.setText("ارسال");
        sendButton.setTextColor(Color.WHITE);
        sendButton.setTextSize(14);
        sendButton.setAllCaps(false);
        sendButton.setBackground(roundRect(ACCENT, 14));
        sendButton.setOnClickListener(view -> submitMessage());
        LinearLayout.LayoutParams buttonParams = new LinearLayout.LayoutParams(
                dp(76), dp(52));
        buttonParams.setMargins(dp(8), 0, 0, 0);
        composer.addView(sendButton, buttonParams);
        root.addView(composer);
        setContentView(root);
    }

    private void updateEndpointStatus() {
        if (!hasSecureEndpoint()) {
            status.setText("برای اتصال، آدرس HTTPS سرور را پیکربندی کنید");
            status.setTextColor(Color.rgb(255, 195, 111));
        } else {
            status.setText("آمادهٔ گفتگو");
            status.setTextColor(MUTED);
        }
    }

    private boolean hasSecureEndpoint() {
        String endpoint = BuildConfig.API_BASE_URL.trim();
        Uri uri = Uri.parse(endpoint);
        return "https".equalsIgnoreCase(uri.getScheme()) && uri.getHost() != null;
    }

    private void submitMessage() {
        String message = input.getText().toString().trim();
        if (requestInProgress || message.isEmpty()) {
            return;
        }
        if (!hasSecureEndpoint()) {
            addMessage(
                    "نشانی سرور تنظیم نشده است. مقدار API_BASE_URL را هنگام ساخت برنامه روی نشانی HTTPS سرور خود قرار دهید.",
                    false, true);
            return;
        }

        addMessage(message, true, false);
        input.setText("");
        TextView waiting = addMessage("در حال دریافت پاسخ…", false, false);
        setRequestInProgress(true);

        requests.execute(() -> {
            String reply;
            boolean failed = false;
            try {
                reply = requestReply(message);
            } catch (IOException | JSONException error) {
                reply = error.getMessage() == null
                        ? "ارتباط با سرور ممکن نشد."
                        : error.getMessage();
                failed = true;
            }
            final String result = reply;
            final boolean isFailure = failed;
            runOnUiThread(() -> {
                waiting.setText(result);
                if (isFailure) {
                    waiting.setTextColor(Color.rgb(255, 192, 199));
                }
                setRequestInProgress(false);
                scrollToBottom();
            });
        });
    }

    private String requestReply(String message) throws IOException, JSONException {
        String base = BuildConfig.API_BASE_URL.replaceAll("/+$", "");
        HttpURLConnection connection = (HttpURLConnection) new URL(base + "/chat").openConnection();
        connection.setRequestMethod("POST");
        connection.setConnectTimeout(15000);
        connection.setReadTimeout(45000);
        connection.setDoOutput(true);
        connection.setRequestProperty("Content-Type", "application/json; charset=utf-8");
        connection.setRequestProperty("Accept", "application/json");
        try {
            byte[] body = new JSONObject().put("message", message)
                    .toString().getBytes(StandardCharsets.UTF_8);
            connection.setFixedLengthStreamingMode(body.length);
            try (OutputStream output = connection.getOutputStream()) {
                output.write(body);
            }

            int responseCode = connection.getResponseCode();
            InputStream response = responseCode >= 200 && responseCode < 300
                    ? connection.getInputStream() : connection.getErrorStream();
            String responseBody = readFully(response);
            JSONObject result = new JSONObject(responseBody);
            if (responseCode < 200 || responseCode >= 300) {
                throw new IOException(result.optString(
                        "error", "خطا در پاسخ سرور (" + responseCode + ")."));
            }
            String reply = result.optString("reply", "").trim();
            if (reply.isEmpty()) {
                throw new IOException("پاسخ سرور خالی بود.");
            }
            return reply;
        } finally {
            connection.disconnect();
        }
    }

    private String readFully(InputStream stream) throws IOException {
        if (stream == null) {
            return "";
        }
        try (InputStream inputStream = stream;
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[4096];
            int read;
            while ((read = inputStream.read(buffer)) != -1) {
                output.write(buffer, 0, read);
            }
            return output.toString(StandardCharsets.UTF_8.name());
        }
    }

    private TextView addMessage(String message, boolean isUser, boolean isError) {
        LinearLayout row = new LinearLayout(this);
        row.setGravity(isUser ? Gravity.START : Gravity.END);
        TextView bubble = new TextView(this);
        bubble.setText(message);
        bubble.setTextColor(isError ? Color.rgb(255, 192, 199) : TEXT);
        bubble.setTextSize(15);
        bubble.setLineSpacing(dp(2), 1f);
        bubble.setPadding(dp(15), dp(11), dp(15), dp(11));
        bubble.setBackground(roundRect(isUser ? USER_BUBBLE : BOT_BUBBLE, 17));
        bubble.setMaxWidth((int) (getResources().getDisplayMetrics().widthPixels * 0.82f));
        row.addView(bubble);
        LinearLayout.LayoutParams rowParams = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        rowParams.bottomMargin = dp(14);
        conversation.addView(row, rowParams);
        scrollToBottom();
        return bubble;
    }

    private void setRequestInProgress(boolean inProgress) {
        requestInProgress = inProgress;
        sendButton.setEnabled(!inProgress);
        sendButton.setAlpha(inProgress ? 0.6f : 1f);
    }

    private void scrollToBottom() {
        scroll.post(() -> scroll.fullScroll(View.FOCUS_DOWN));
    }

    private GradientDrawable roundRect(int color, int radiusDp) {
        GradientDrawable drawable = new GradientDrawable();
        drawable.setColor(color);
        drawable.setCornerRadius(dp(radiusDp));
        return drawable;
    }

    private int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }

    @Override
    protected void onDestroy() {
        requests.shutdownNow();
        super.onDestroy();
    }
}
