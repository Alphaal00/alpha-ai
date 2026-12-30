import tempfile
import unittest
from pathlib import Path

from alpha_teacher import LearningProgress, build_lesson, diagnose_level, evaluate_quiz


class TeacherCoreTests(unittest.TestCase):
    def test_diagnostic_levels(self):
        self.assertEqual(diagnose_level(1, 5), "beginner")
        self.assertEqual(diagnose_level(3, 5), "intermediate")
        self.assertEqual(diagnose_level(5, 5), "advanced")

    def test_lesson_is_level_adaptive(self):
        lesson = build_lesson("ریاضی", "beginner", ["جمع"])
        self.assertEqual(lesson["topic"], "ریاضی")
        self.assertEqual(len(lesson["steps"]), 4)
        self.assertEqual(lesson["known_points"], ["جمع"])

    def test_quiz_feedback_and_next_action(self):
        result = evaluate_quiz(["2", "3", "wrong"], ["2", "3", "4"])
        self.assertEqual(result["correct"], 2)
        self.assertEqual(result["next_action"], "practice")

    def test_answer_normalization_accepts_persian_and_ascii_digits(self):
        result = evaluate_quiz(["5", "ك"], ["۵", "ک"])
        self.assertEqual(result["correct"], 2)
        self.assertEqual(result["score"], 1.0)

    def test_progress_persists_and_is_user_scoped(self):
        with tempfile.TemporaryDirectory() as folder:
            store = LearningProgress(Path(folder) / "progress.sqlite3")
            store.record("learner-a", "fractions", 0.6)
            store.record("learner-a", "fractions", 0.9)
            store.record("learner-b", "fractions", 0.2)
            self.assertEqual(store.get("learner-a", "fractions")["attempts"], 2)
            self.assertEqual(store.get("learner-a", "fractions")["best_score"], 0.9)
            self.assertEqual(store.get("learner-b", "fractions")["best_score"], 0.2)

    def test_invalid_quiz_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_quiz([], [])


if __name__ == "__main__":
    unittest.main()
