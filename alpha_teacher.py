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


def evaluate_quiz(answers, answer_key):
    """Score boolean/normalized answer matches and return corrective feedback."""
    if not answer_key:
        raise ValueError("answer_key cannot be empty")
    if len(answers) != len(answer_key):
        raise ValueError("answers and answer_key must have equal length")
    correct = sum(str(a).strip().casefold() == str(k).strip().casefold()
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
