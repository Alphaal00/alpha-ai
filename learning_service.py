"""Authenticated teacher-centered learning service backed by ALPHA SQLite memory."""
from alpha_teacher import LearningProgress, build_lesson, evaluate_quiz
import engine

# Small verified starter quiz bank. Answers are kept on the server, not sent by clients.
QUIZZES = {
    "math-basics-fa-01": {
        "topic": "ریاضی پایه",
        "title": "تمرین جمع ساده",
        "questions": [
            {"question": "۲ + ۳ چند می‌شود؟", "choices": ["۴", "۵", "۶"]},
            {"question": "۷ + ۱ چند می‌شود؟", "choices": ["۸", "۹", "۷"]},
            {"question": "۴ + ۴ چند می‌شود؟", "choices": ["۶", "۷", "۸"]}
        ],
        "answer_key": ["۵", "۸", "۸"]
    }
}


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
    lesson["next_step"] = "برای تمرین نمونه، شناسه math-basics-fa-01 را در بخش آزمون باز کن."
    return lesson


def get_quiz(quiz_id):
    quiz = QUIZZES.get(quiz_id)
    if quiz is None:
        raise ValueError("unknown quiz_id")
    return {
        "quiz_id": quiz_id,
        "topic": quiz["topic"],
        "title": quiz["title"],
        "questions": quiz["questions"]
    }


def assess(user_id, quiz_id, answers):
    quiz = QUIZZES.get(quiz_id)
    if quiz is None:
        raise ValueError("unknown quiz_id")
    if not isinstance(answers, list):
        raise ValueError("answers must be an array")
    result = evaluate_quiz(answers, quiz["answer_key"])
    _store().record(user_id, quiz["topic"], result["score"])
    result["topic"] = quiz["topic"]
    result["next_lesson_level"] = _level_from_progress(
        _store().get(user_id, quiz["topic"])
    )
    return result


def get_progress(user_id, topic):
    if not isinstance(topic, str) or not topic.strip():
        raise ValueError("topic must be a non-empty string")
    return _store().get(user_id, topic.strip())
