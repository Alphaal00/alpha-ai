package com.mohammadamin.alphaai60;

import android.app.Activity;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Bundle;
import android.text.InputFilter;
import android.text.InputType;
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

import java.io.IOException;
import java.security.GeneralSecurityException;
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
    private AuthTokenStore tokenStore;
    private LocalCore localCore;
    private AuthApi authApi;
    private LinearLayout root;
    private LinearLayout content;
    private LinearLayout conversation;
    private ScrollView scroll;
    private EditText chatInput;
    private Button chatSend;
    private TextView status;
    private JSONObject currentUser;
    private String pendingEmail = "";
    private boolean requestInProgress;

    interface Task<T> {
        T run() throws Exception;
    }

    interface Result<T> {
        void accept(T value, Exception error);
    }

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        Window window = getWindow();
        window.setStatusBarColor(BACKGROUND);
        window.setNavigationBarColor(BACKGROUND);
        window.getDecorView().setLayoutDirection(View.LAYOUT_DIRECTION_RTL);
        localCore = new LocalCore(this);
        try {
            tokenStore = new AuthTokenStore(this);
        } catch (GeneralSecurityException | IOException error) {
            showAuth("ورود", "ذخیره‌سازی امن نشست در این دستگاه آماده نیست.");
            return;
        }
        try {
            authApi = new AuthApi(BuildConfig.API_BASE_URL);
        } catch (IOException error) {
            authApi = null;
        }
        handleAuthLink(getIntent().getData());
        if (authApi == null) {
            showAuth("حالت مستقل آفلاین", "سرور آنلاین تنظیم نشده است. می‌توانید از هسته محلی و حافظه SQLite همین دستگاه استفاده کنید.");
            addButton("شروع گفتگوی آفلاین", this::showOfflineChat);
            return;
        }
        loadExistingSession();
    }

    @Override
    protected void onNewIntent(android.content.Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        handleAuthLink(intent.getData());
    }

    private void handleAuthLink(Uri uri) {
        if (uri == null || !"alphaai".equals(uri.getScheme())
                || !"auth-callback".equals(uri.getHost())) {
            return;
        }
        Uri fragment = uri.getFragment() == null
                ? Uri.EMPTY
                : Uri.parse("https://callback/?" + uri.getFragment());
        String tokenHash = firstNonEmpty(
                uri.getQueryParameter("token_hash"),
                fragment.getQueryParameter("token_hash"));
        String type = firstNonEmpty(
                uri.getQueryParameter("type"),
                fragment.getQueryParameter("type"));
        String accessToken = firstNonEmpty(
                uri.getQueryParameter("access_token"),
                fragment.getQueryParameter("access_token"));
        String refreshToken = firstNonEmpty(
                uri.getQueryParameter("refresh_token"),
                fragment.getQueryParameter("refresh_token"));
        if (tokenHash == null && accessToken != null && refreshToken != null) {
            if (authApi == null) {
                showAuth("تأیید ایمیل", "نشانی سرور HTTPS پیکربندی نشده است.");
                return;
            }
            try {
                JSONObject session = new JSONObject()
                        .put("access_token", accessToken)
                        .put("refresh_token", refreshToken)
                        .put("token_type", "bearer");
                tokenStore.save(session);
                String callbackType = firstNonEmpty(
                        type, fragment.getQueryParameter("type"));
                if ("recovery".equals(callbackType)) {
                    showSettings("نشست بازیابی معتبر است؛ رمز عبور جدید را وارد کنید.");
                } else {
                    loadProfile();
                }
            } catch (Exception error) {
                clearLocalSession();
                showAuth("تأیید ایمیل", messageOf(error));
            }
            return;
        }
        if (authApi == null || tokenHash == null || type == null) {
            showAuth("تأیید ایمیل", "پیوند تأیید نامعتبر است یا پیکربندی سرور کامل نیست.");
            return;
        }
        showAuth("تأیید ایمیل", "در حال بررسی پیوند امن…");
        execute(() -> authApi.verify(tokenHash, type), (response, error) -> {
            if (error != null) {
                showAuth("تأیید ایمیل", messageOf(error));
                return;
            }
            try {
                JSONObject session = response.optJSONObject("session");
                if (session != null) {
                    tokenStore.save(session);
                }
                if ("recovery".equals(type) && session != null) {
                    showSettings("نشست بازیابی معتبر است؛ رمز عبور جدید را وارد کنید.");
                } else if (session != null) {
                    loadProfile();
                } else {
                    showAuth("تأیید ایمیل", "ایمیل تأیید شد. اکنون وارد حساب شوید.");
                }
            } catch (Exception saveError) {
                showAuth("تأیید ایمیل", messageOf(saveError));
            }
        });
    }

    private String firstNonEmpty(String first, String second) {
        if (first != null && !first.isEmpty()) {
            return first;
        }
        return second == null || second.isEmpty() ? null : second;
    }

    private void loadExistingSession() {
        execute(() -> {
            JSONObject session = tokenStore.load();
            if (session == null) {
                return null;
            }
            String accessToken = session.optString("access_token");
            try {
                return authApi.profile(accessToken);
            } catch (AuthApi.ApiException error) {
                if (error.status != 401) {
                    throw error;
                }
                JSONObject refreshed = authApi.refresh(session.optString("refresh_token"));
                JSONObject newSession = refreshed.optJSONObject("session");
                if (newSession == null) {
                    throw error;
                }
                tokenStore.save(newSession);
                return authApi.profile(newSession.optString("access_token"));
            }
        }, (response, error) -> {
            if (error != null || response == null) {
                clearLocalSession();
                showLogin(error == null ? null : messageOf(error));
                return;
            }
            currentUser = response.optJSONObject("user");
            showChat();
        });
    }

    private void execute(Task<JSONObject> task, Result<JSONObject> result) {
        if (authApi == null) {
            result.accept(null, new IOException("نشانی امن سرور HTTPS تنظیم نشده است."));
            return;
        }
        requests.execute(() -> {
            JSONObject value = null;
            Exception failure = null;
            try {
                value = task.run();
            } catch (Exception error) {
                failure = error;
            }
            JSONObject finalValue = value;
            Exception finalFailure = failure;
            runOnUiThread(() -> result.accept(finalValue, finalFailure));
        });
    }

    private void showLogin(String error) {
        showAuth("ورود به حساب", error);
        EditText email = addField("ایمیل", false);
        EditText password = addField("رمز عبور", true);
        addButton("ورود", () -> {
            String enteredEmail = email.getText().toString().trim();
            String enteredPassword = password.getText().toString();
            pendingEmail = enteredEmail;
            execute(() -> authApi.login(enteredEmail, enteredPassword), (response, failure) -> {
                if (failure != null) {
                    if (failure instanceof AuthApi.ApiException
                            && "email_not_verified".equals(((AuthApi.ApiException) failure).code)) {
                        showVerification(enteredEmail, messageOf(failure));
                    } else {
                        showLogin(messageOf(failure));
                    }
                    return;
                }
                acceptSession(response, "ورود موفق بود.");
            });
        });
        addLink("حساب ندارید؟ ثبت‌نام", () -> showRegistration(null));
        addLink("فراموشی رمز عبور", () -> showForgotPassword(null));
        addLink("استفاده از هسته مستقل آفلاین", this::showOfflineChat);
        addLink("پیوند تأیید ایمیل را باز کنید", () ->
                showVerification(pendingEmail, "ایمیل تأیید خود را باز کنید یا دوباره ارسال کنید."));
    }

    private void showRegistration(String error) {
        showAuth("ساخت حساب", error);
        EditText email = addField("ایمیل", false);
        EditText password = addField("رمز عبور (حداقل ۱۲ نویسه)", true);
        EditText confirm = addField("تکرار رمز عبور", true);
        addButton("ثبت‌نام", () -> {
            String enteredEmail = email.getText().toString().trim();
            String firstPassword = password.getText().toString();
            String secondPassword = confirm.getText().toString();
            if (!firstPassword.equals(secondPassword)) {
                showRegistration("رمزهای عبور یکسان نیستند.");
                return;
            }
            pendingEmail = enteredEmail;
            execute(() -> authApi.register(enteredEmail, firstPassword), (response, failure) -> {
                if (failure != null) {
                    showRegistration(messageOf(failure));
                    return;
                }
                if (response.optJSONObject("session") == null) {
                    showVerification(enteredEmail, response.optString(
                            "message", "برای تکمیل ثبت‌نام ایمیل خود را تأیید کنید."));
                } else {
                    acceptSession(response, "حساب ساخته شد.");
                }
            });
        });
        addLink("بازگشت به ورود", () -> showLogin(null));
    }

    private void showForgotPassword(String error) {
        showAuth("بازیابی رمز عبور", error);
        EditText email = addField("ایمیل حساب", false);
        email.setText(pendingEmail);
        addButton("ارسال پیوند بازیابی", () -> {
            String enteredEmail = email.getText().toString().trim();
            execute(() -> authApi.recover(enteredEmail), (response, failure) -> {
                if (failure != null) {
                    showForgotPassword(messageOf(failure));
                    return;
                }
                pendingEmail = enteredEmail;
                showAuth("بررسی ایمیل", response.optString("message"));
                addLink("بازگشت به ورود", () -> showLogin(null));
            });
        });
        addLink("بازگشت به ورود", () -> showLogin(null));
    }

    private void showVerification(String email, String message) {
        pendingEmail = email == null ? "" : email;
        showAuth("تأیید ایمیل", message);
        TextView address = addText(pendingEmail);
        address.setTextDirection(View.TEXT_DIRECTION_LTR);
        addButton("ارسال دوبارهٔ ایمیل تأیید", () -> execute(
                () -> authApi.resendVerification(pendingEmail),
                (response, failure) -> showVerification(
                        pendingEmail,
                        failure == null ? response.optString("message") : messageOf(failure))));
        addButton("ایمیل را تأیید کردم؛ ورود", () -> showLogin(null));
        addLink("بازیابی رمز عبور", () -> showForgotPassword(null));
    }

    private void acceptSession(JSONObject response, String message) {
        JSONObject session = response.optJSONObject("session");
        if (session == null) {
            showVerification(pendingEmail, response.optString(
                    "message", "برای ادامه ایمیل خود را تأیید کنید."));
            return;
        }
        try {
            tokenStore.save(session);
            loadProfile();
        } catch (Exception error) {
            clearLocalSession();
            showLogin(messageOf(error));
        }
    }

    private void loadProfile() {
        execute(() -> authApi.profile(tokenStore), (response, error) -> {
            if (error != null) {
                clearLocalSession();
                showLogin(messageOf(error));
                return;
            }
            currentUser = response.optJSONObject("user");
            showChat();
        });
    }

    private void showChat() {
        buildBase("ALPHA AI 6.0", true);
        addMessage("سلام! من ALPHA AI 6.0 هستم. چطور می‌توانم کمکتان کنم؟", false, false);
        LinearLayout composer = new LinearLayout(this);
        composer.setGravity(Gravity.CENTER_VERTICAL);
        composer.setPadding(dp(12), dp(12), dp(12), dp(14));
        composer.setBackgroundColor(PANEL);
        chatInput = new EditText(this);
        chatInput.setSingleLine(true);
        chatInput.setTextColor(TEXT);
        chatInput.setHintTextColor(MUTED);
        chatInput.setHint("پیامتان را بنویسید...");
        chatInput.setTextSize(15);
        chatInput.setPadding(dp(15), dp(11), dp(15), dp(11));
        chatInput.setBackground(roundRect(Color.rgb(11, 17, 32), 14));
        chatInput.setFilters(new InputFilter[]{new InputFilter.LengthFilter(10000)});
        chatInput.setImeOptions(EditorInfo.IME_ACTION_SEND);
        chatInput.setOnEditorActionListener((view, actionId, event) -> {
            if (actionId == EditorInfo.IME_ACTION_SEND) {
                submitMessage();
                return true;
            }
            return false;
        });
        composer.addView(chatInput, new LinearLayout.LayoutParams(0, dp(52), 1));
        chatSend = new Button(this);
        chatSend.setText("ارسال");
        chatSend.setTextColor(Color.WHITE);
        chatSend.setAllCaps(false);
        chatSend.setBackground(roundRect(ACCENT, 14));
        chatSend.setOnClickListener(view -> submitMessage());
        LinearLayout.LayoutParams sendParams = new LinearLayout.LayoutParams(dp(76), dp(52));
        sendParams.setMargins(dp(8), 0, 0, 0);
        composer.addView(chatSend, sendParams);
        root.addView(composer);
        setContentView(root);
    }

    private void showOfflineChat() {
        buildBase(NativeAlphaCore.isAvailable()
                ? "ALPHA CORE 7.0 / Rust | آفلاین"
                : "ALPHA CORE 6.0 / سازگاری Java | آفلاین", false);
        addText("این حالت روی همین گوشی اجرا می‌شود؛ بدون اینترنت، حساب کاربری یا API مدل خارجی. یادداشت‌ها در SQLite محلی ذخیره می‌شوند.");
        addButton("نمایش وضعیت هسته", () -> addMessage(localCore.respond("وضعیت"), false, false));
        addButton("نمایش حافظه محلی", () -> addMessage(localCore.respond("حافظه"), false, false));
        addButton("پاک کردن یادداشت‌های محلی", () -> addMessage(localCore.respond("پاک کردن حافظه"), false, false));
        if (authApi != null) {
            addLink("بازگشت به ورود آنلاین", () -> showLogin(null));
        }
        for (LocalCore.Message message : localCore.recentMessages(30)) {
            addMessage(message.content, "user".equals(message.role), false);
        }
        LinearLayout composer = new LinearLayout(this);
        composer.setGravity(Gravity.CENTER_VERTICAL);
        composer.setPadding(dp(12), dp(12), dp(12), dp(14));
        composer.setBackgroundColor(PANEL);
        chatInput = new EditText(this);
        chatInput.setSingleLine(true);
        chatInput.setTextColor(TEXT);
        chatInput.setHintTextColor(MUTED);
        chatInput.setHint("پیام آفلاین خود را بنویسید...");
        chatInput.setTextSize(15);
        chatInput.setPadding(dp(15), dp(11), dp(15), dp(11));
        chatInput.setBackground(roundRect(Color.rgb(11, 17, 32), 14));
        chatInput.setFilters(new InputFilter[]{new InputFilter.LengthFilter(10000)});
        chatInput.setImeOptions(EditorInfo.IME_ACTION_SEND);
        chatInput.setOnEditorActionListener((view, actionId, event) -> {
            if (actionId == EditorInfo.IME_ACTION_SEND) {
                submitOfflineMessage();
                return true;
            }
            return false;
        });
        composer.addView(chatInput, new LinearLayout.LayoutParams(0, dp(52), 1));
        chatSend = new Button(this);
        chatSend.setText("ارسال");
        chatSend.setTextColor(Color.WHITE);
        chatSend.setAllCaps(false);
        chatSend.setBackground(roundRect(ACCENT, 14));
        chatSend.setOnClickListener(view -> submitOfflineMessage());
        LinearLayout.LayoutParams sendParams = new LinearLayout.LayoutParams(dp(76), dp(52));
        sendParams.setMargins(dp(8), 0, 0, 0);
        composer.addView(chatSend, sendParams);
        root.addView(composer);
        setContentView(root);
        scrollToBottom();
    }

    private void submitOfflineMessage() {
        String message = chatInput.getText().toString().trim();
        if (message.isEmpty()) return;
        chatInput.setText("");
        addMessage(message, true, false);
        String reply = localCore.respond(message);
        addMessage(reply, false, false);
    }

    private void submitMessage() {
        String message = chatInput.getText().toString().trim();
        if (message.isEmpty() || requestInProgress) {
            return;
        }
        addMessage(message, true, false);
        chatInput.setText("");
        TextView waiting = addMessage("در حال دریافت پاسخ…", false, false);
        setBusy(true);
        execute(() -> authApi.chat(message, tokenStore), (response, error) -> {
            if (error != null) {
                waiting.setText(messageOf(error));
                waiting.setTextColor(Color.rgb(255, 192, 199));
                if (error instanceof AuthApi.ApiException
                        && ((AuthApi.ApiException) error).status == 401) {
                    clearLocalSession();
                    showLogin("نشست شما پایان یافته است؛ دوباره وارد شوید.");
                    return;
                }
            } else {
                waiting.setText(response.optString("reply", "پاسخ خالی از سرور."));
            }
            setBusy(false);
            scrollToBottom();
        });
    }

    private void setBusy(boolean busy) {
        requestInProgress = busy;
        if (chatSend != null) {
            chatSend.setEnabled(!busy);
            chatSend.setAlpha(busy ? 0.6f : 1f);
        }
    }

    private void showProfile() {
        execute(() -> authApi.profile(tokenStore), (response, error) -> {
            if (error != null) {
                if (error instanceof AuthApi.ApiException
                        && ((AuthApi.ApiException) error).status == 401) {
                    clearLocalSession();
                    showLogin("نشست شما پایان یافته است؛ دوباره وارد شوید.");
                } else {
                    showProfilePage(error);
                }
                return;
            }
            currentUser = response.optJSONObject("user");
            showProfilePage(null);
        });
    }

    private void showProfilePage(Exception error) {
        buildBase("حساب کاربری", false);
        if (error != null) {
            addText(messageOf(error));
        }
        if (currentUser != null) {
            addText("ایمیل: " + currentUser.optString("email"));
            addText("نقش: " + (currentUser.optBoolean("is_owner") ? "مالک" : "کاربر"));
            addText("وضعیت ایمیل: " + (currentUser.optBoolean("email_confirmed")
                    ? "تأییدشده" : "در انتظار تأیید"));
            String displayName = currentUser.optString("display_name");
            if (!displayName.isEmpty()) {
                addText("نام نمایشی: " + displayName);
            }
        }
        addButton("تنظیمات حساب", () -> showSettings(null));
        addButton("بازگشت به گفتگو", this::showChat);
        addButton("خروج از حساب", this::logout);
    }

    private void showSettings(String message) {
        buildBase("تنظیمات حساب", false);
        if (message != null) {
            addText(message);
        }
        if (currentUser != null) {
            addText("ایمیل: " + currentUser.optString("email"));
        }
        EditText displayName = addField("نام نمایشی", false);
        if (currentUser != null) {
            displayName.setText(currentUser.optString("display_name"));
        }
        addButton("ذخیرهٔ پروفایل", () -> execute(
                () -> authApi.updateProfile(tokenStore, displayName.getText().toString()),
                (response, error) -> {
                    if (error != null) {
                        showSettings(messageOf(error));
                    } else {
                        currentUser = response.optJSONObject("user");
                        showSettings("پروفایل ذخیره شد.");
                    }
                }));
        EditText newPassword = addField("رمز جدید (حداقل ۱۲ نویسه)", true);
        addButton("تغییر رمز عبور", () -> {
            String password = newPassword.getText().toString();
            execute(() -> authApi.updatePassword(tokenStore, password), (response, error) -> {
                if (error != null) {
                    showSettings(messageOf(error));
                } else {
                    showSettings("رمز عبور تغییر کرد.");
                }
            });
        });
        addButton("بازگشت به پروفایل", this::showProfile);
        addButton("خروج از حساب", this::logout);
    }

    private void logout() {
        String token;
        try {
            token = accessToken();
        } catch (Exception error) {
            clearLocalSession();
            showLogin(messageOf(error));
            return;
        }
        setBusy(true);
        execute(() -> {
            Exception revokeError = null;
            try {
                authApi.logout(token);
            } catch (Exception error) {
                revokeError = error;
            }
            tokenStore.clear();
            if (revokeError != null) {
                throw revokeError;
            }
            return new JSONObject().put("logged_out", true);
        }, (response, error) -> {
            clearLocalSession();
            currentUser = null;
            showLogin(error == null ? null
                    : "نشست محلی پاک شد؛ لغو نشست آنلاین کامل نشد. دوباره وارد شوید.");
        });
    }

    private void clearLocalSession() {
        try {
            tokenStore.clear();
        } catch (Exception ignored) {
            // Report storage failures through the login screen where possible.
        }
    }

    private String accessToken() throws Exception {
        JSONObject session = tokenStore.load();
        if (session == null || session.optString("access_token").isEmpty()) {
            throw new AuthApi.ApiException(401, "unauthorized", "لطفاً وارد حساب شوید.");
        }
        return session.getString("access_token");
    }

    private void showAuth(String title, String error) {
        buildBase(title, false);
        if (error != null && !error.isEmpty()) {
            addText(error);
        }
    }

    private void buildBase(String title, boolean showProfileButton) {
        root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(BACKGROUND);
        root.setLayoutDirection(View.LAYOUT_DIRECTION_RTL);

        LinearLayout header = new LinearLayout(this);
        header.setGravity(Gravity.CENTER_VERTICAL);
        header.setPadding(dp(18), dp(16), dp(18), dp(16));
        header.setBackgroundColor(PANEL);
        LinearLayout brand = new LinearLayout(this);
        brand.setOrientation(LinearLayout.VERTICAL);
        TextView heading = new TextView(this);
        heading.setText(title);
        heading.setTextColor(TEXT);
        heading.setTextSize(18);
        heading.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        brand.addView(heading);
        status = new TextView(this);
        status.setText("⚡ ALPHA AI 6.0");
        status.setTextColor(MUTED);
        status.setTextSize(12);
        brand.addView(status);
        header.addView(brand, new LinearLayout.LayoutParams(0,
                LinearLayout.LayoutParams.WRAP_CONTENT, 1));
        if (showProfileButton) {
            Button profile = new Button(this);
            profile.setText("پروفایل");
            profile.setAllCaps(false);
            profile.setOnClickListener(view -> showProfile());
            header.addView(profile, new LinearLayout.LayoutParams(
                    LinearLayout.LayoutParams.WRAP_CONTENT, dp(48)));
        }
        root.addView(header);

        scroll = new ScrollView(this);
        scroll.setFillViewport(true);
        content = new LinearLayout(this);
        content.setOrientation(LinearLayout.VERTICAL);
        content.setPadding(dp(18), dp(20), dp(18), dp(20));
        scroll.addView(content, new ScrollView.LayoutParams(
                ScrollView.LayoutParams.MATCH_PARENT,
                ScrollView.LayoutParams.WRAP_CONTENT));
        root.addView(scroll, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, 0, 1));
        conversation = content;
        setContentView(root);
    }

    private EditText addField(String label, boolean password) {
        TextView caption = addText(label);
        caption.setTextColor(MUTED);
        EditText field = new EditText(this);
        field.setSingleLine(true);
        field.setTextColor(TEXT);
        field.setHintTextColor(MUTED);
        field.setTextSize(15);
        field.setPadding(dp(14), dp(10), dp(14), dp(10));
        field.setBackground(roundRect(Color.rgb(11, 17, 32), 12));
        field.setInputType(password
                ? InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD
                : InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_EMAIL_ADDRESS);
        field.setFilters(new InputFilter[]{new InputFilter.LengthFilter(password ? 128 : 254)});
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, dp(54));
        params.bottomMargin = dp(12);
        content.addView(field, params);
        return field;
    }

    private TextView addText(String text) {
        TextView view = new TextView(this);
        view.setText(text);
        view.setTextColor(TEXT);
        view.setTextSize(15);
        view.setLineSpacing(dp(2), 1f);
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        params.bottomMargin = dp(10);
        content.addView(view, params);
        return view;
    }

    private void addButton(String label, Runnable action) {
        Button button = new Button(this);
        button.setText(label);
        button.setAllCaps(false);
        button.setTextColor(Color.WHITE);
        button.setBackground(roundRect(ACCENT, 14));
        button.setOnClickListener(view -> action.run());
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, dp(52));
        params.bottomMargin = dp(10);
        content.addView(button, params);
    }

    private void addLink(String label, Runnable action) {
        TextView link = addText(label);
        link.setTextColor(Color.rgb(126, 174, 255));
        link.setGravity(Gravity.CENTER);
        link.setOnClickListener(view -> action.run());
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

    private void scrollToBottom() {
        if (scroll != null) {
            scroll.post(() -> scroll.fullScroll(View.FOCUS_DOWN));
        }
    }

    private String messageOf(Exception error) {
        if (error instanceof AuthApi.ApiException) {
            return error.getMessage();
        }
        String message = error.getMessage();
        return message == null || message.isEmpty()
                ? "ارتباط با سرور ممکن نشد."
                : message;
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
