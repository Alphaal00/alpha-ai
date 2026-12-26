package com.mohammadamin.alphaai60;

import android.net.Uri;

import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;

final class AuthApi {
    private static final int MAX_RESPONSE_BYTES = 128 * 1024;
    private final String baseUrl;

    static final class ApiException extends IOException {
        final int status;
        final String code;

        ApiException(int status, String code, String message) {
            super(message);
            this.status = status;
            this.code = code;
        }
    }

    interface TokenStore {
        JSONObject load() throws Exception;
        void save(JSONObject session) throws Exception;
        void clear() throws Exception;
    }

    interface AuthenticatedRequest {
        JSONObject run(String accessToken) throws IOException, JSONException;
    }

    AuthApi(String baseUrl) throws IOException {
        Uri uri = Uri.parse(baseUrl == null ? "" : baseUrl.trim());
        if (!"https".equalsIgnoreCase(uri.getScheme()) || uri.getHost() == null) {
            throw new IOException("نشانی امن سرور HTTPS پیکربندی نشده است.");
        }
        this.baseUrl = baseUrl.trim().replaceAll("/+$", "");
    }

    JSONObject register(String email, String password) throws IOException, JSONException {
        return post("/auth/register", new JSONObject()
                .put("email", email)
                .put("password", password), null);
    }

    JSONObject login(String email, String password) throws IOException, JSONException {
        return post("/auth/login", new JSONObject()
                .put("email", email)
                .put("password", password), null);
    }

    JSONObject recover(String email) throws IOException, JSONException {
        return post("/auth/recover", new JSONObject().put("email", email), null);
    }

    JSONObject resendVerification(String email) throws IOException, JSONException {
        return post("/auth/resend-verification", new JSONObject().put("email", email), null);
    }

    JSONObject verify(String tokenHash, String type) throws IOException, JSONException {
        return post("/auth/verify", new JSONObject()
                .put("token_hash", tokenHash)
                .put("type", type), null);
    }

    JSONObject refresh(String refreshToken) throws IOException, JSONException {
        return post("/auth/refresh",
                new JSONObject().put("refresh_token", refreshToken), null);
    }

    JSONObject profile(String accessToken) throws IOException, JSONException {
        return request("GET", "/auth/me", null, accessToken);
    }

    JSONObject profile(TokenStore tokens) throws Exception {
        return withSessionRefresh(tokens, this::profile);
    }

    JSONObject updateProfile(String accessToken, String displayName)
            throws IOException, JSONException {
        return post("/auth/profile", new JSONObject().put("display_name", displayName), accessToken);
    }

    JSONObject updateProfile(TokenStore tokens, String displayName) throws Exception {
        return withSessionRefresh(tokens,
                accessToken -> updateProfile(accessToken, displayName));
    }

    JSONObject updatePassword(String accessToken, String password)
            throws IOException, JSONException {
        return post("/auth/password", new JSONObject().put("password", password), accessToken);
    }

    JSONObject updatePassword(TokenStore tokens, String password) throws Exception {
        return withSessionRefresh(tokens,
                accessToken -> updatePassword(accessToken, password));
    }

    void logout(String accessToken) throws IOException, JSONException {
        post("/auth/logout", new JSONObject(), accessToken);
    }

    JSONObject chat(String message, TokenStore tokens) throws Exception {
        JSONObject body = new JSONObject().put("message", message);
        JSONObject session = tokens.load();
        if (session == null) {
            throw new ApiException(401, "unauthorized", "لطفاً وارد حساب شوید.");
        }
        try {
            return post("/chat", body, session.optString("access_token"));
        } catch (ApiException error) {
            if (error.status != 401) {
                throw error;
            }
            JSONObject refreshed = refresh(session.optString("refresh_token"));
            JSONObject replacement = refreshed.optJSONObject("session");
            if (replacement == null) {
                throw error;
            }
            tokens.save(replacement);
            return post("/chat", body, replacement.optString("access_token"));
        }
    }

    private JSONObject post(String path, JSONObject body, String accessToken)
            throws IOException, JSONException {
        return request("POST", path, body, accessToken);
    }

    private JSONObject withSessionRefresh(TokenStore tokens, AuthenticatedRequest request)
            throws Exception {
        JSONObject session = tokens.load();
        if (session == null) {
            throw new ApiException(401, "unauthorized", "لطفاً وارد حساب شوید.");
        }
        try {
            return request.run(session.optString("access_token"));
        } catch (ApiException error) {
            if (error.status != 401) {
                throw error;
            }
            JSONObject refreshed = refresh(session.optString("refresh_token"));
            JSONObject replacement = refreshed.optJSONObject("session");
            if (replacement == null) {
                throw error;
            }
            tokens.save(replacement);
            return request.run(replacement.optString("access_token"));
        }
    }

    private JSONObject request(String method, String path, JSONObject body, String accessToken)
            throws IOException, JSONException {
        HttpURLConnection connection = (HttpURLConnection) new URL(baseUrl + path).openConnection();
        connection.setRequestMethod(method);
        connection.setConnectTimeout(15000);
        connection.setReadTimeout(45000);
        connection.setRequestProperty("Accept", "application/json");
        if (accessToken != null && !accessToken.isEmpty()) {
            connection.setRequestProperty("Authorization", "Bearer " + accessToken);
        }
        if (body != null) {
            byte[] bytes = body.toString().getBytes(StandardCharsets.UTF_8);
            connection.setDoOutput(true);
            connection.setRequestProperty("Content-Type", "application/json; charset=utf-8");
            connection.setFixedLengthStreamingMode(bytes.length);
            try (OutputStream output = connection.getOutputStream()) {
                output.write(bytes);
            }
        }
        try {
            int status = connection.getResponseCode();
            InputStream response = status >= 200 && status < 300
                    ? connection.getInputStream() : connection.getErrorStream();
            String responseBody = readFully(response);
            JSONObject result = responseBody.isEmpty() ? new JSONObject() : new JSONObject(responseBody);
            if (status < 200 || status >= 300) {
                throw new ApiException(
                        status,
                        result.optString("code", "request_failed"),
                        result.optString("error", "درخواست انجام نشد."));
            }
            return result;
        } finally {
            connection.disconnect();
        }
    }

    private String readFully(InputStream stream) throws IOException {
        if (stream == null) {
            return "";
        }
        try (InputStream input = stream;
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[4096];
            int total = 0;
            int count;
            while ((count = input.read(buffer)) != -1) {
                total += count;
                if (total > MAX_RESPONSE_BYTES) {
                    throw new IOException("پاسخ سرور بیش از حد بزرگ است.");
                }
                output.write(buffer, 0, count);
            }
            return output.toString(StandardCharsets.UTF_8.name());
        }
    }
}
