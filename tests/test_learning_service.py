import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import learning_service


class LearningServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "alpha-test.sqlite3"
        self.store_patch = patch.object(
            learning_service, "_store",
            return_value=learning_service.LearningProgress(self.db)
        )
        self.store_patch.start()

    def tearDown(self):
        self.store_patch.stop()
        self.temp.cleanup()

    def test_first_lesson_defaults_to_beginner(self):
        lesson = learning_service.create_lesson("user-1", "ریاضی پایه")
        self.assertEqual(lesson["level"], "beginner")
        self.assertTrue(lesson["teaching_material"]["content_available"])
        self.assertIn("definition", lesson["teaching_material"])
        self.assertEqual(lesson["available_quizzes"], ["math-basics-fa-01"])

    def test_unknown_topic_does_not_invent_content(self):
        lesson = learning_service.create_lesson("user-1", "نجوم پیشرفته")
        self.assertFalse(lesson["teaching_material"]["content_available"])
        self.assertEqual(lesson["available_quizzes"], [])

    def test_quiz_hides_answer_key(self):
        quiz = learning_service.get_quiz("math-basics-fa-01")
        self.assertEqual(len(quiz["questions"]), 3)
        self.assertNotIn("answer_key", quiz)

    def test_quiz_bank_contains_multiple_topics(self):
        self.assertEqual(
            learning_service.get_quiz("math-multiplication-fa-01")["topic"], "ضرب"
        )
        self.assertEqual(
            learning_service.get_quiz("math-subtraction-fa-01")["topic"], "تفریق"
        )

    def test_assessment_is_saved_and_changes_level(self):
        result = learning_service.assess(
            "user-1", "math-basics-fa-01", ["۵", "۸", "۸"]
        )
        self.assertEqual(result["mastery"], "proficient")
        self.assertEqual(result["next_lesson_level"], "advanced")
        progress = learning_service.get_progress("user-1", "ریاضی پایه")
        self.assertEqual(progress["attempts"], 1)
        self.assertEqual(progress["best_score"], 1.0)

    def test_user_progress_is_isolated(self):
        learning_service.assess("user-1", "math-basics-fa-01", ["۵", "۸", "۸"])
        self.assertIsNone(learning_service.get_progress("user-2", "ریاضی پایه"))

    def test_review_completion_uses_server_assessment(self):
        review_store = learning_service.SpacedReviewStore(self.db)
        with patch.object(learning_service, "_review_store", return_value=review_store):
            result = learning_service.complete_review(
                "user-1", "math-basics-fa-01", 0.9, now=1000
            )
            self.assertEqual(result["review"]["interval_days"], 1)
            due = learning_service.next_review("user-1", now=1000 + 86400)
            self.assertTrue(due["due"])
            self.assertEqual(due["quiz"]["quiz_id"], "math-basics-fa-01")

    def test_review_schedule_is_user_isolated(self):
        review_store = learning_service.SpacedReviewStore(self.db)
        with patch.object(learning_service, "_review_store", return_value=review_store):
            learning_service.complete_review(
                "user-1", "math-basics-fa-01", 0.3, now=1000
            )
            self.assertFalse(learning_service.next_review(
                "user-2", now=1000 + 86400
            )["due"])

    def test_invalid_quiz_rejected(self):
        with self.assertRaises(ValueError):
            learning_service.assess("user-1", "unknown", [])


if __name__ == "__main__":
    unittest.main()
