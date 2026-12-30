package com.mohammadamin.alphaai60;

import java.nio.charset.StandardCharsets;

/** Thin Java boundary for the shared native ALPHA CORE 7 library. */
final class NativeAlphaCore {
    private static final boolean AVAILABLE;

    static {
        boolean loaded = false;
        try {
            System.loadLibrary("alpha_jni");
            loaded = true;
        } catch (UnsatisfiedLinkError | SecurityException ignored) {
            // Keep the existing Java fallback usable on unsupported devices/builds.
        }
        AVAILABLE = loaded;
    }

    private NativeAlphaCore() { }

    static boolean isAvailable() {
        return AVAILABLE;
    }

    static String process(String input) {
        if (!AVAILABLE || input == null || input.isEmpty()) {
            return null;
        }
        try {
            byte[] result = nativeProcess(input.getBytes(StandardCharsets.UTF_8));
            if (result == null || result.length == 0) {
                return null;
            }
            return new String(result, StandardCharsets.UTF_8);
        } catch (UnsatisfiedLinkError | RuntimeException ignored) {
            return null;
        }
    }

    private static native byte[] nativeProcess(byte[] input);
}
