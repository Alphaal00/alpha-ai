"""Authenticated teacher-centered learning service backed by ALPHA SQLite memory."""
from alpha_teacher import (
    LearningProgress, SpacedReviewStore, build_lesson, build_teaching_material, evaluate_quiz
)
import engine

# Reviewed starter questions. Correct answers remain on the server.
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
    },
    "math-multiplication-fa-01": {
        "topic": "ضرب",
        "title": "تمرین مفهوم ضرب",
        "questions": [
            {"question": "۳ گروه ۴تایی چند عضو دارند؟", "choices": ["۷", "۱۲", "۹"]},
            {"question": "۵ × ۲ چند می‌شود؟", "choices": ["۱۰", "۷", "۱۲"]},
            {"question": "۴ + ۴ + ۴ برابر کدام ضرب است؟", "choices": ["۲ × ۴", "۳ × ۴", "۴ × ۴"]}
        ],
        "answer_key": ["۱۲", "۱۰", "۳ × ۴"]
    },
    "math-subtraction-fa-01": {
        "topic": "تفریق",
        "title": "تمرین باقی‌مانده",
        "questions": [
            {"question": "۷ − ۲ چند می‌شود؟", "choices": ["۵", "۹", "۴"]},
            {"question": "۹ − ۴ چند می‌شود؟", "choices": ["۶", "۵", "۴"]},
            {"question": "از ۸، سه واحد کم کنیم چه می‌ماند؟", "choices": ["۶", "۵", "۴"]}
        ],
        "answer_key": ["۵", "۵", "۵"]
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
    lesson["teaching_material"] = build_teaching_material(topic, level)
    lesson["available_quizzes"] = [
        quiz_id for quiz_id, quiz in QUIZZES.items()
        if quiz["topic"] == topic
    ]
    lesson["next_step"] = (
        "پس از مطالعه، یکی از آزمون‌های مرتبط را انجام بده."
        if lesson["available_quizzes"]
        else "برای این موضوع هنوز آزمون آماده‌ای وجود ندارد."
    )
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



def _review_store():
    return SpacedReviewStore(engine.DATABASE_PATH)


def next_review(user_id, now=None):
    item = _review_store().next_due(user_id, now=now)
    if item is None:
        return {"due": False, "message": "اکنون مرور زمان‌بندی‌شده‌ای سررسید نشده است."}
    quiz = get_quiz(item["quiz_id"])
    return {"due": True, "review": item, "quiz": quiz}


def complete_review(user_id, quiz_id, score, now=None):
    quiz = QUIZZES.get(quiz_id)
    if quiz is None:
        raise ValueError("unknown quiz_id")
    review = _review_store().complete(
        user_id, quiz_id, quiz["topic"], score, now=now
    )
    return {"review": review, "message": "زمان مرور بعدی بر اساس نتیجه تنظیم شد."}
