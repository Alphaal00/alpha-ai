package com.mohammadamin.alphaai60;

/** Optional JNI bridge to the offline Rust core; Java fallback remains available. */
final class NativeAlphaCore {
    private static final boolean AVAILABLE;

    static {
        boolean loaded = false;
        try {
            System.loadLibrary("alpha_core");
            loaded = true;
        } catch (UnsatisfiedLinkError | SecurityException ignored) {
            // The Java compatibility core remains available on builds without the .so.
        }
        AVAILABLE = loaded;
    }

    private NativeAlphaCore() { }

    static boolean isAvailable() {
        return AVAILABLE;
    }

    static String respond(String input) {
        if (!AVAILABLE || input == null || input.trim().isEmpty()) {
            return null;
        }
        try {
            String result = nativeRespond(input);
            return result == null || result.isEmpty() ? null : result;
        } catch (LinkageError ignored) {
            return null;
        }
    }

    static String version() {
        if (!AVAILABLE) {
            return "Java compatibility core";
        }
        try {
            return nativeVersion();
        } catch (LinkageError ignored) {
            return "Rust core loaded; version unavailable";
        }
    }

    private static native String nativeRespond(String input);
    private static native String nativeVersion();
}
