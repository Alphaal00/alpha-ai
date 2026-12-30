import tempfile
import unittest
from pathlib import Path

from alpha_memory import AlphaMemory


class AlphaMemoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "alpha-memory-test.db"
        self.memory = AlphaMemory(self.path)

    def tearDown(self):
        self.temp.cleanup()

    def test_persists_across_instances(self):
        self.memory.remember("کاربر ترجیح می‌دهد پاسخ‌ها فارسی باشند", user_id="u1",
                             category="preference")
        reopened = AlphaMemory(self.path)
        rows = reopened.recall("فارسی", user_id="u1")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["category"], "preference")

    def test_users_are_isolated(self):
        self.memory.remember("یادداشت خصوصی", user_id="u1")
        self.assertEqual(self.memory.recall(user_id="u2"), [])

    def test_duplicate_memory_updates_instead_of_duplicating(self):
        first = self.memory.remember("یک واقعیت", user_id="u1")
        second = self.memory.remember("یک واقعیت", user_id="u1", source="confirmed")
        self.assertEqual(first, second)
        self.assertEqual(self.memory.count("u1"), 1)
        self.assertEqual(self.memory.recall(user_id="u1")[0]["source"], "confirmed")

    def test_forget_is_scoped_to_owner(self):
        memory_id = self.memory.remember("متن", user_id="u1")
        self.assertFalse(self.memory.forget(memory_id, user_id="u2"))
        self.assertTrue(self.memory.forget(memory_id, user_id="u1"))
        self.assertEqual(self.memory.count("u1"), 0)

    def test_forget_all_only_removes_selected_user(self):
        self.memory.remember("اول", user_id="u1")
        self.memory.remember("دوم", user_id="u2")
        self.assertEqual(self.memory.forget_all("u1"), 1)
        self.assertEqual(self.memory.count("u1"), 0)
        self.assertEqual(self.memory.count("u2"), 1)


    def test_auto_learns_explicit_stable_preference(self):
        learned = self.memory.learn_from_message(
            "ترجیح می‌دهم پاسخ‌ها به زبان فارسی باشد", user_id="u1"
        )
        self.assertEqual(len(learned), 1)
        rows = self.memory.recall("فارسی", user_id="u1")
        self.assertEqual(rows[0]["category"], "preference")
        self.assertIn("فارسی", rows[0]["content"])

    def test_new_value_replaces_old_value_for_same_key(self):
        self.memory.learn_from_message(
            "ترجیح می‌دهم پاسخ‌ها به زبان فارسی باشد", user_id="u1"
        )
        self.memory.learn_from_message(
            "ترجیح می‌دهم پاسخ‌ها به زبان انگلیسی باشد", user_id="u1"
        )
        self.assertEqual(self.memory.count("u1"), 1)
        rows = self.memory.recall("انگلیسی", user_id="u1")
        self.assertEqual(len(rows), 1)
        self.assertIn("انگلیسی", rows[0]["content"])

    def test_sensitive_content_is_not_learned(self):
        learned = self.memory.learn_from_message(
            "یادت باشه رمز عبور من secret123 است", user_id="u1"
        )
        self.assertEqual(learned, [])
        self.assertEqual(self.memory.count("u1"), 0)

    def test_recall_is_ranked_by_token_overlap(self):
        self.memory.remember("پروژه ALPHA با هسته Rust", user_id="u1")
        self.memory.remember("ترجیح پاسخ فارسی", user_id="u1")
        rows = self.memory.recall("پروژه Rust", user_id="u1")
        self.assertEqual(rows[0]["content"], "پروژه ALPHA با هسته Rust")
        self.assertEqual(
            self.memory.recall("پروژه", user_id="u1")[0]["content"],
            "پروژه ALPHA با هسته Rust",
        )

    def test_rejects_invalid_values(self):
        with self.assertRaises(ValueError):
            self.memory.remember(" ")
        with self.assertRaises(ValueError):
            self.memory.remember("text", confidence=1.5)


if __name__ == "__main__":
    unittest.main()
