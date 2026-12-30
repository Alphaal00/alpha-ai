package com.mohammadamin.alphaai60;

import org.json.JSONObject;
import org.junit.Test;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.fail;

public class AuthApiResponseTest {

    @Test
    public void acceptsSuccessfulJsonObject() throws Exception {
        JSONObject result = AuthApi.parseResponse(200, "{\"message\":\"ok\"}");
        assertEquals("ok", result.getString("message"));
    }

    @Test
    public void rejectsEmptySuccessfulResponseWithReadableError() throws Exception {
        try {
            AuthApi.parseResponse(200, "");
            fail("Expected an invalid-response exception");
        } catch (AuthApi.ApiException error) {
            assertEquals(200, error.status);
            assertEquals("invalid_response", error.code);
            assertNotNull(error.getMessage());
        }
    }

    @Test
    public void rejectsJsonStringWithoutCrashing() throws Exception {
        try {
            AuthApi.parseResponse(200, "\"rate\"");
            fail("Expected an invalid-response exception");
        } catch (AuthApi.ApiException error) {
            assertEquals("invalid_response", error.code);
            assertNotNull(error.getMessage());
        }
    }

    @Test
    public void mapsHttp400ToReadableError() throws Exception {
        try {
            AuthApi.parseResponse(400, "{\"error\":\"Invalid email\",\"code\":\"bad_input\"}");
            fail("Expected HTTP 400 exception");
        } catch (AuthApi.ApiException error) {
            assertEquals(400, error.status);
            assertEquals("bad_input", error.code);
            assertEquals("Invalid email", error.getMessage());
        }
    }

    @Test
    public void mapsNonJsonHttp400ToReadableError() throws Exception {
        try {
            AuthApi.parseResponse(400, "Bad Request");
            fail("Expected HTTP 400 exception");
        } catch (AuthApi.ApiException error) {
            assertEquals(400, error.status);
            assertNotNull(error.getMessage());
            assertEquals("request_failed", error.code);
        }
    }

    @Test
    public void mapsRateLimit429EvenWhenBodyIsPlainText() throws Exception {
        try {
            AuthApi.parseResponse(429, "\"rate\"");
            fail("Expected HTTP 429 exception");
        } catch (AuthApi.ApiException error) {
            assertEquals(429, error.status);
            assertEquals("rate_limited", error.code);
            assertNotNull(error.getMessage());
        }
    }
}
