"""Authenticated teacher-centered learning service backed by ALPHA SQLite memory."""
from alpha_teacher import LearningProgress, build_lesson, evaluate_quiz
import engine


def _store():
    return LearningProgress(engine.DATABASE_PATH)


def _level_from_progress(progress):
    if progress is None:
        return "beginner"
    score = progress["last_score"]
    if score < 0.4:
        return "beginner"
    if score < 0.8:
        return "intermediate"
    return "advanced"


def create_lesson(user_id, topic, level=None, known_points=()):
    if not isinstance(topic, str) or not topic.strip():
        raise ValueError("topic must be a non-empty string")
    topic = topic.strip()
    if level is None:
        level = _level_from_progress(_store().get(user_id, topic))
    lesson = build_lesson(topic, level, known_points)
    lesson["progress"] = _store().get(user_id, topic)
    lesson["next_step"] = "پس از مطالعه، پاسخ تمرین‌ها را برای ارزیابی ثبت کن."
    return lesson


def assess(user_id, topic, answers, answer_key):
    if not isinstance(topic, str) or not topic.strip():
        raise ValueError("topic must be a non-empty string")
    if not isinstance(answers, list) or not isinstance(answer_key, list):
        raise ValueError("answers and answer_key must be arrays")
    result = evaluate_quiz(answers, answer_key)
    _store().record(user_id, topic.strip(), result["score"])
    result["topic"] = topic.strip()
    result["next_lesson_level"] = _level_from_progress(
        _store().get(user_id, topic.strip())
    )
    return result


def get_progress(user_id, topic):
    if not isinstance(topic, str) or not topic.strip():
        raise ValueError("topic must be a non-empty string")
    return _store().get(user_id, topic.strip())
