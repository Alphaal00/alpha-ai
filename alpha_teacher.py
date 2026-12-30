"""ALPHA teacher-centered learning core.

This module provides deterministic teaching-session structure, assessment,
feedback, and SQLite progress tracking. It is a pedagogical layer, not a
trained language model and does not generate subject-matter explanations.
"""
from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path

LEVELS = ("beginner", "intermediate", "advanced")


def diagnose_level(correct_answers: int, total_questions: int) -> str:
    if total_questions <= 0 or not 0 <= correct_answers <= total_questions:
        raise ValueError("invalid diagnostic score")
    ratio = correct_answers / total_questions
    if ratio < 0.4:
        return "beginner"
    if ratio < 0.8:
        return "intermediate"
    return "advanced"


def build_lesson(topic: str, learner_level: str, known_points=()):
    """Return a structured lesson outline for a later language-generation layer."""
    topic = topic.strip()
    if not topic:
        raise ValueError("topic is required")
    if learner_level not in LEVELS:
        raise ValueError("unsupported learner level")
    steps = {
        "beginner": [
            "هدف درس و پیش‌نیازها را روشن کن.",
            "مفهوم را با زبان ساده و یک مثال روزمره توضیح بده.",
            "یک مثال حل‌شده را مرحله‌به‌مرحله نشان بده.",
            "یک تمرین کوتاه با راهنمایی ارائه کن."
        ],
        "intermediate": [
            "دانسته‌های قبلی را به مفهوم جدید وصل کن.",
            "قاعده یا سازوکار اصلی را با مثال توضیح بده.",
            "دو مثال با سطح دشواری متفاوت حل کن.",
            "تمرین مستقل و پرسش چرایی ارائه کن."
        ],
        "advanced": [
            "تعریف دقیق، فرض‌ها و محدودیت‌ها را مشخص کن.",
            "روش را با مفاهیم نزدیک مقایسه کن.",
            "یک مسئله چندمرحله‌ای یا کاربرد واقعی بررسی کن.",
            "از یادگیرنده بخواه استدلال و راه‌حل خود را دفاع کند."
        ]
    }
    return {
        "topic": topic,
        "level": learner_level,
        "known_points": [str(x) for x in known_points],
        "steps": steps[learner_level],
        "check_for_understanding": True,
        "finish_with_retrieval_practice": True
    }


def _normalize_answer(value):
    """Normalize common Persian/Arabic digit and letter variants."""
    translation = str.maketrans(
        "۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩كي",
        "01234567890123456789کی"
    )
    return str(value).strip().translate(translation).casefold()


def evaluate_quiz(answers, answer_key):
    """Score normalized answers and return corrective feedback."""
    if not isinstance(answers, (list, tuple)) or not isinstance(answer_key, (list, tuple)):
        raise ValueError("answers and answer_key must be arrays")
    if not answer_key:
        raise ValueError("answer_key cannot be empty")
    if len(answers) != len(answer_key):
        raise ValueError("answers and answer_key must have equal length")
    correct = sum(_normalize_answer(a) == _normalize_answer(k)
                  for a, k in zip(answers, answer_key))
    total = len(answer_key)
    score = correct / total
    if score < 0.5:
        stage, feedback, action = (
            "needs_support",
            "بخشی از مفهوم هنوز روشن نشده است؛ توضیح ساده‌تر و مثال حل‌شده لازم است.",
            "reteach"
        )
    elif score < 0.8:
        stage, feedback, action = (
            "developing",
            "پایه‌ها در حال شکل‌گیری است؛ یک تمرین هدفمند دیگر انجام بده.",
            "practice"
        )
    else:
        stage, feedback, action = (
            "proficient",
            "نتیجه نشان‌دهنده تسلط اولیه است؛ با یک مسئله تازه آن را تثبیت کن.",
            "advance"
        )
    return {
        "correct": correct, "total": total, "score": score,
        "mastery": stage, "feedback": feedback, "next_action": action
    }


class LearningProgress:
    """Small local SQLite store; callers must supply a stable, isolated user_id."""

    def __init__(self, db_path="alpha_learning_progress.sqlite3"):
        self.db_path = str(db_path)
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS learning_progress (
                    user_id TEXT NOT NULL,
                    topic TEXT NOT NULL,
                    attempts INTEGER NOT NULL DEFAULT 0,
                    best_score REAL NOT NULL DEFAULT 0,
                    last_score REAL NOT NULL DEFAULT 0,
                    updated_at INTEGER NOT NULL,
                    PRIMARY KEY (user_id, topic)
                )
            """)

    def _connect(self):
        return sqlite3.connect(self.db_path)

    def record(self, user_id: str, topic: str, score: float):
        if not user_id.strip() or not topic.strip():
            raise ValueError("user_id and topic are required")
        if not 0.0 <= score <= 1.0:
            raise ValueError("score must be between 0 and 1")
        with self._connect() as db:
            db.execute("""
                INSERT INTO learning_progress
                    (user_id, topic, attempts, best_score, last_score, updated_at)
                VALUES (?, ?, 1, ?, ?, ?)
                ON CONFLICT(user_id, topic) DO UPDATE SET
                    attempts = attempts + 1,
                    best_score = MAX(best_score, excluded.best_score),
                    last_score = excluded.last_score,
                    updated_at = excluded.updated_at
            """, (user_id, topic, score, score, int(time.time())))

    def get(self, user_id: str, topic: str):
        with self._connect() as db:
            row = db.execute("""
                SELECT attempts, best_score, last_score, updated_at
                FROM learning_progress WHERE user_id = ? AND topic = ?
            """, (user_id, topic)).fetchone()
        if row is None:
            return None
        return {
            "attempts": row[0], "best_score": row[1],
            "last_score": row[2], "updated_at": row[3]
        }


# Curated, reviewed starter material. Unknown topics receive a safe lesson scaffold,
# never fabricated subject facts.
LESSON_LIBRARY = {
    "جمع": {
        "definition": "جمع یعنی کنار هم گذاشتن مقدارها برای پیدا کردن مجموع آن‌ها.",
        "example": "اگر ۲ سیب داشته باشی و ۳ سیب دیگر بگیری، مجموع ۲ + ۳ = ۵ سیب است.",
        "worked_steps": ["از عدد ۲ شروع کن.", "سه واحد جلو برو: ۳، ۴، ۵.", "پس حاصل ۲ + ۳ برابر ۵ است."],
        "common_mistake": "علامت جمع را با تفریق اشتباه نکن؛ در جمع مقدارها با هم ترکیب می‌شوند.",
        "practice": "۴ + ۲ را حساب کن و توضیح بده چگونه به پاسخ رسیدی."
    },
    "ضرب": {
        "definition": "ضرب راه کوتاه‌تری برای جمع کردن چند گروه مساوی است.",
        "example": "۳ گروه ۴تایی یعنی ۴ + ۴ + ۴ = ۱۲، پس ۳ × ۴ = ۱۲.",
        "worked_steps": ["تعداد گروه‌ها را مشخص کن: ۳ گروه.", "تعداد هر گروه را مشخص کن: ۴.", "۴ را سه بار جمع کن؛ حاصل ۱۲ است."],
        "common_mistake": "در ۳ × ۴، عدد ۳ تعداد گروه‌ها و ۴ تعداد اعضای هر گروه است؛ حاصل در هر دو حالت ۱۲ می‌شود.",
        "practice": "۵ گروه ۲تایی چند عضو دارند؟ آن را با جمع تکراری هم نشان بده."
    },
    "تفریق": {
        "definition": "تفریق یعنی کم کردن یک مقدار از مقدار دیگر و پیدا کردن باقی‌مانده.",
        "example": "اگر ۷ مداد داشته باشی و ۲ مداد را بدهی، ۷ − ۲ = ۵ مداد باقی می‌ماند.",
        "worked_steps": ["از ۷ شروع کن.", "دو واحد به عقب برگرد: ۶ و ۵.", "پس حاصل ۷ − ۲ برابر ۵ است."],
        "common_mistake": "در تفریق ترتیب عددها مهم است؛ ۷ − ۲ با ۲ − ۷ یکسان نیست.",
        "practice": "۹ − ۴ را حساب کن و با یک مثال روزمره توضیح بده."
    },
    "ریاضی پایه": {
        "definition": "ریاضی پایه به شناخت عددها و انجام عملیات اصلی مانند جمع، تفریق و ضرب می‌پردازد.",
        "example": "برای محاسبه ۲ + ۳، سه واحد پس از عدد ۲ را می‌شماریم و به ۵ می‌رسیم.",
        "worked_steps": ["عملیات موردنیاز را از روی علامت تشخیص بده.", "عدد شروع را مشخص کن.", "عملیات را مرحله‌به‌مرحله انجام بده.", "پاسخ را با یک روش دیگر بررسی کن."],
        "common_mistake": "پیش از محاسبه، علامت عملیات را دقیق بخوان.",
        "practice": "۶ + ۳ را حل کن و روش خود را توضیح بده."
    }
}


def build_teaching_material(topic: str, learner_level: str):
    """Return reviewed starter explanations for supported topics."""
    if learner_level not in LEVELS:
        raise ValueError("unsupported learner level")
    normalized = topic.strip().casefold()
    item = next(
        (value for key, value in LESSON_LIBRARY.items() if key.casefold() == normalized),
        None
    )
    if item is None:
        return {
            "content_available": False,
            "notice": "برای این موضوع هنوز محتوای علمی تأییدشده در کتابخانه آموزشی ثبت نشده است.",
            "teacher_prompt": "ابتدا منبع معتبر و سطح یادگیرنده را مشخص کن؛ سپس مفهوم، مثال و تمرین را با ارجاع به منبع ارائه بده."
        }
    material = dict(item)
    if learner_level == "beginner":
        material["teaching_style"] = "زبان ساده، مثال روزمره و گام‌های کوتاه"
    elif learner_level == "intermediate":
        material["teaching_style"] = "پیوند با دانسته‌های قبلی و مقایسه دو روش حل"
    else:
        material["teaching_style"] = "تحلیل روش، بررسی محدودیت‌ها و تعمیم به مسئله تازه"
    material["content_available"] = True
    return material


class SpacedReviewStore:
    """SQLite spaced-review scheduler, isolated by authenticated user and quiz."""
    def __init__(self, db_path="alpha_learning_progress.sqlite3"):
        self.db_path = str(db_path)
        with sqlite3.connect(self.db_path) as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS learning_reviews (
                    user_id TEXT NOT NULL, quiz_id TEXT NOT NULL, topic TEXT NOT NULL,
                    due_at INTEGER NOT NULL, interval_days INTEGER NOT NULL DEFAULT 0,
                    repetitions INTEGER NOT NULL DEFAULT 0, last_score REAL,
                    updated_at INTEGER NOT NULL, PRIMARY KEY (user_id, quiz_id)
                )
            """)

    def _connect(self):
        return sqlite3.connect(self.db_path)

    def complete(self, user_id, quiz_id, topic, score, now=None):
        if not user_id.strip() or not quiz_id.strip() or not topic.strip():
            raise ValueError("user_id, quiz_id and topic are required")
        if not isinstance(score, (int, float)) or not 0 <= score <= 1:
            raise ValueError("score must be between 0 and 1")
        now = int(time.time()) if now is None else int(now)
        previous = self.get(user_id, quiz_id)
        old_interval = previous["interval_days"] if previous else 0
        old_repetitions = previous["repetitions"] if previous else 0
        if score < 0.5:
            interval, repetitions = 1, 0
        elif score < 0.8:
            interval, repetitions = max(2, old_interval + 1), old_repetitions + 1
        else:
            interval = 1 if old_interval == 0 else max(old_interval + 1, round(old_interval * 1.8))
            repetitions = old_repetitions + 1
        due_at = now + interval * 86400
        with self._connect() as db:
            db.execute("""
                INSERT INTO learning_reviews
                    (user_id, quiz_id, topic, due_at, interval_days, repetitions, last_score, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id, quiz_id) DO UPDATE SET
                    topic=excluded.topic, due_at=excluded.due_at,
                    interval_days=excluded.interval_days, repetitions=excluded.repetitions,
                    last_score=excluded.last_score, updated_at=excluded.updated_at
            """, (user_id, quiz_id, topic, due_at, interval, repetitions, score, now))
        return self.get(user_id, quiz_id)

    def get(self, user_id, quiz_id):
        with self._connect() as db:
            row = db.execute("""
                SELECT quiz_id, topic, due_at, interval_days, repetitions, last_score
                FROM learning_reviews WHERE user_id=? AND quiz_id=?
            """, (user_id, quiz_id)).fetchone()
        if row is None:
            return None
        return dict(zip(("quiz_id", "topic", "due_at", "interval_days", "repetitions", "last_score"), row))

    def next_due(self, user_id, now=None):
        now = int(time.time()) if now is None else int(now)
        with self._connect() as db:
            row = db.execute("""
                SELECT quiz_id, topic, due_at, interval_days, repetitions, last_score
                FROM learning_reviews WHERE user_id=? AND due_at<=?
                ORDER BY due_at ASC LIMIT 1
            """, (user_id, now)).fetchone()
        if row is None:
            return None
        return dict(zip(("quiz_id", "topic", "due_at", "interval_days", "repetitions", "last_score"), row))
