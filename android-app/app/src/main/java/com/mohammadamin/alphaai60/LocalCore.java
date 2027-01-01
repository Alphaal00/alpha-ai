package com.mohammadamin.alphaai60;

import android.content.ContentValues;
import android.content.Context;
import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import android.database.sqlite.SQLiteOpenHelper;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

final class LocalCore extends SQLiteOpenHelper {
    private static final String DB_NAME = "alpha_local_core.db";
    private static final int DB_VERSION = 2;

    static final class Message {
        final String role;
        final String content;
        Message(String role, String content) {
            this.role = role;
            this.content = content;
        }
    }

    private NeuralIntentCore neuralCore;

    LocalCore(Context context) {
        super(context, DB_NAME, null, DB_VERSION);
    }

    @Override
    public void onCreate(SQLiteDatabase db) {
        db.execSQL("CREATE TABLE messages (id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT NOT NULL, content TEXT NOT NULL, created_at INTEGER NOT NULL)");
        db.execSQL("CREATE TABLE notes (id INTEGER PRIMARY KEY AUTOINCREMENT, content TEXT NOT NULL, created_at INTEGER NOT NULL)");
        db.execSQL("CREATE TABLE model_state (name TEXT PRIMARY KEY NOT NULL, value TEXT NOT NULL)");
    }

    @Override
    public void onUpgrade(SQLiteDatabase db, int oldVersion, int newVersion) {
        if (oldVersion < 2) {
            db.execSQL("CREATE TABLE IF NOT EXISTS model_state (name TEXT PRIMARY KEY NOT NULL, value TEXT NOT NULL)");
        }
    }

    synchronized String respond(String input) {
        if (input == null || input.trim().isEmpty()) {
            return "پیام خالی است.";
        }
        String message = input.trim();
        SQLiteDatabase db = getWritableDatabase();
        saveMessage(db, "user", message);
        String clean = normalize(message);
        String answer;

        if (clean.equals("وضعیت") || clean.equals("status")) {
            Cursor cursor = db.rawQuery("SELECT COUNT(*) FROM messages", null);
            int count = 0;
            try {
                if (cursor.moveToFirst()) count = cursor.getInt(0);
            } finally {
                cursor.close();
            }
            String coreLabel = NativeAlphaCore.isAvailable()
                    ? "ALPHA CORE 7.0 / Rust"
                    : "ALPHA CORE 6.0 / Java compatibility";
            String nativeStatus = NativeAlphaCore.isAvailable()
                    ? "متصل؛ " + NativeAlphaCore.version()
                    : "در دسترس نیست؛ مسیر سازگار Java فعال است";
            answer = coreLabel + ": فعال\n"
                    + "حالت: کاملاً آفلاین\n"
                    + "موتور بومی Rust: " + nativeStatus + "\n"
                    + "حافظه SQLite: فعال\n"
                    + "تعداد پیام‌ها: " + count;
        } else if (clean.equals("حافظه") || clean.equals("memory")) {
            answer = readNotes(db);
        } else if (clean.startsWith("یادداشت ") || clean.startsWith("note ")) {
            String note = message.substring(message.indexOf(' ') + 1).trim();
            if (note.isEmpty()) {
                answer = "متن یادداشت خالی است.";
            } else {
                ContentValues values = new ContentValues();
                values.put("content", note);
                values.put("created_at", System.currentTimeMillis());
                db.insertOrThrow("notes", null, values);
                answer = "یادداشت در حافظه SQLite همین دستگاه ذخیره شد.";
            }
        } else if (clean.equals("پاک کردن حافظه")) {
            db.delete("notes", null, null);
            answer = "یادداشت‌های محلی پاک شدند.";
        } else {
            String rustAnswer = NativeAlphaCore.respond(message);
            if (rustAnswer != null) {
                answer = rustAnswer;
            } else {
                NeuralIntentCore.Prediction prediction = null;
                if (!NativeAlphaCore.isAvailable()) {
                    if (neuralCore == null) neuralCore = new NeuralIntentCore(db);
                    prediction = neuralCore.predict(message);
                }

                if (prediction != null && prediction.confidence >= 0.78
                        && "greeting".equals(prediction.label)) {
                    answer = "سلام! من ALPHA CORE هستم؛ شبکه عصبی محلی و حافظه SQLite روی همین دستگاه فعال‌اند.";
                } else if (prediction != null && prediction.confidence >= 0.78
                        && "thanks".equals(prediction.label)) {
                    answer = "خواهش می‌کنم؛ خوشحالم که مفید بودم.";
                } else if (prediction != null && prediction.confidence >= 0.78
                        && "identity".equals(prediction.label)) {
                    answer = "من ALPHA AI هستم؛ هسته مستقل آفلاین با شبکه عصبی کوچک تشخیص نیت و حافظه SQLite. این مدل هنوز زبان‌ساز عمومی نیست.";
                } else if (prediction != null && prediction.confidence >= 0.78
                        && "help".equals(prediction.label)) {
                    answer = "فرمان‌های آفلاین: یادداشت <متن>، حافظه، وضعیت، پاک کردن حافظه. شبکه عصبی فعلی پنج نیت پایه را تشخیص می‌دهد.";
                } else if (prediction != null && prediction.confidence >= 0.78
                        && "wellbeing".equals(prediction.label)) {
                    answer = "هسته محلی فعال است؛ شبکه عصبی کوچک و حافظه SQLite در دسترس‌اند.";
                } else if (isGreeting(clean)) {
                    answer = "سلام! من ALPHA CORE هستم؛ هسته محلی و مستقل روی همین دستگاه.";
                } else if (clean.equals("خوبی") || clean.equals("حالت چطوره") || clean.equals("چطوری")) {
                    answer = "ممنون؛ هسته آفلاین فعال است و حافظه محلی در دسترس است.";
                } else if (clean.equals("ممنون") || clean.equals("مرسی") || clean.equals("سپاس") || clean.equals("thanks")) {
                    answer = "خواهش می‌کنم.";
                } else if (clean.equals("کمک") || clean.equals("راهنما") || clean.equals("help")) {
                    answer = "فرمان‌های آفلاین:\n• یادداشت <متن> — ذخیره در حافظه\n• حافظه — نمایش یادداشت‌ها\n• وضعیت — وضعیت هسته\n• پاک کردن حافظه — حذف یادداشت‌ها";
                } else if (clean.contains("تو کی هستی") || clean.contains("اسمت چیه") || clean.equals("who are you")) {
                    answer = "من ALPHA AI هستم. این حالت از شبکه عصبی کوچک محلی و حافظه SQLite استفاده می‌کند و به مدل ابری متصل نیست.";
                } else {
                    answer = "پیامت در حافظه گفتگو ذخیره شد؛ اما دانش نسخه آفلاین فعلی برای پاسخ دقیق به این موضوع کافی نیست. هسته عصبی فعلی فقط نیت‌های پایه را تشخیص می‌دهد و هنوز مدل زبانی عمومی نیست.";
                }
            }
        }

        saveMessage(db, "assistant", answer);
        return answer;
    }

    synchronized List<Message> recentMessages(int limit) {
        List<Message> result = new ArrayList<>();
        try (Cursor cursor = getReadableDatabase().rawQuery(
                "SELECT role, content FROM messages ORDER BY id DESC LIMIT ?",
                new String[]{String.valueOf(Math.max(1, Math.min(limit, 100)))})) {
            while (cursor.moveToNext()) {
                result.add(0, new Message(cursor.getString(0), cursor.getString(1)));
            }
        }
        return result;
    }

    private void saveMessage(SQLiteDatabase db, String role, String content) {
        ContentValues values = new ContentValues();
        values.put("role", role);
        values.put("content", content);
        values.put("created_at", System.currentTimeMillis());
        db.insertOrThrow("messages", null, values);
    }

    private String readNotes(SQLiteDatabase db) {
        StringBuilder result = new StringBuilder("یادداشت‌های ذخیره‌شده در این دستگاه:");
        int count = 0;
        try (Cursor cursor = db.rawQuery(
                "SELECT content FROM notes ORDER BY id DESC LIMIT 20", null)) {
            while (cursor.moveToNext()) {
                count++;
                result.append("\n").append(count).append(". ").append(cursor.getString(0));
            }
        }
        if (count == 0) return "هنوز یادداشتی در حافظه محلی ثبت نشده است.";
        return result.toString();
    }

    private boolean isGreeting(String text) {
        return text.equals("سلام") || text.equals("درود") || text.equals("سلام alpha")
                || text.equals("hello") || text.equals("hi") || text.equals("hey");
    }

    private String normalize(String value) {
        String text = value.trim().toLowerCase(Locale.ROOT)
                .replace('ي', 'ی').replace('ك', 'ک');
        String punctuation = "؟?!.,،؛:";
        int end = text.length();
        while (end > 0 && punctuation.indexOf(text.charAt(end - 1)) >= 0) end--;
        return text.substring(0, end).trim();
    }
}
