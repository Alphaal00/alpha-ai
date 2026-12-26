package com.mohammadamin.alphaai60;

import android.content.Context;
import android.content.SharedPreferences;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;

import org.json.JSONException;
import org.json.JSONObject;

import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyStore;
import java.util.Arrays;

import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

final class AuthTokenStore implements AuthApi.TokenStore {
    private static final String KEY_ALIAS = "alpha-ai-session-v1";
    private static final String PREFS = "alpha_auth";
    private static final String VALUE = "encrypted_session";
    private final SharedPreferences preferences;
    private final KeyStore keyStore;

    AuthTokenStore(Context context) throws GeneralSecurityException, IOException {
        preferences = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        keyStore = KeyStore.getInstance("AndroidKeyStore");
        keyStore.load(null);
    }

    public synchronized void save(JSONObject session) throws GeneralSecurityException {
        SecretKey key = getOrCreateKey();
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key);
        byte[] ciphertext = cipher.doFinal(session.toString().getBytes(StandardCharsets.UTF_8));
        byte[] iv = cipher.getIV();
        ByteBuffer packed = ByteBuffer.allocate(1 + iv.length + ciphertext.length);
        packed.put((byte) iv.length).put(iv).put(ciphertext);
        String encoded = Base64.encodeToString(packed.array(), Base64.NO_WRAP);
        if (!preferences.edit().putString(VALUE, encoded).commit()) {
            throw new GeneralSecurityException("Could not store the encrypted session.");
        }
    }

    public synchronized JSONObject load() throws GeneralSecurityException {
        String encoded = preferences.getString(VALUE, null);
        if (encoded == null) {
            return null;
        }
        byte[] packed = Base64.decode(encoded, Base64.NO_WRAP);
        try {
            ByteBuffer buffer = ByteBuffer.wrap(packed);
            int ivLength = buffer.get() & 0xff;
            if (ivLength < 12 || ivLength > 16 || buffer.remaining() <= ivLength) {
                throw new GeneralSecurityException("Stored session data is invalid.");
            }
            byte[] iv = new byte[ivLength];
            buffer.get(iv);
            byte[] ciphertext = new byte[buffer.remaining()];
            buffer.get(ciphertext);
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(
                    Cipher.DECRYPT_MODE,
                    getOrCreateKey(),
                    new GCMParameterSpec(128, iv));
            byte[] cleartext = cipher.doFinal(ciphertext);
            try {
                return new JSONObject(new String(cleartext, StandardCharsets.UTF_8));
            } catch (JSONException error) {
                throw new GeneralSecurityException("Stored session data is invalid.", error);
            } finally {
                Arrays.fill(cleartext, (byte) 0);
            }
        } catch (RuntimeException | GeneralSecurityException error) {
            clear();
            if (error instanceof GeneralSecurityException) {
                throw (GeneralSecurityException) error;
            }
            throw new GeneralSecurityException("Stored session data is invalid.", error);
        }
    }

    public synchronized void clear() throws GeneralSecurityException {
        if (!preferences.edit().remove(VALUE).commit()) {
            throw new GeneralSecurityException("Could not clear the stored session.");
        }
        if (keyStore.containsAlias(KEY_ALIAS)) {
            keyStore.deleteEntry(KEY_ALIAS);
        }
    }

    private SecretKey getOrCreateKey() throws GeneralSecurityException {
        if (keyStore.containsAlias(KEY_ALIAS)) {
            return (SecretKey) keyStore.getKey(KEY_ALIAS, null);
        }
        KeyGenerator generator = KeyGenerator.getInstance(
                KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore");
        generator.init(new KeyGenParameterSpec.Builder(
                KEY_ALIAS,
                KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setRandomizedEncryptionRequired(true)
                .build());
        return generator.generateKey();
    }
}
