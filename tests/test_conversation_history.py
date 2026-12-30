import sqlite3
import unittest

import engine


class ConversationHistoryTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        engine.initialize_database(self.db)

    def tearDown(self):
        self.db.close()

    def test_history_returns_recent_messages_for_current_user(self):
        engine.respond(self.db, "سلام", user_id="user-a")
        engine.respond(self.db, "ممنون", user_id="user-a")
        engine.respond(self.db, "سلام", user_id="user-b")

        history = engine.respond(self.db, "تاریخچه", user_id="user-a")

        self.assertIn("۱۰ پیام آخر گفتگو", history)
        self.assertIn("شما", history)
        self.assertIn("ALPHA", history)
        self.assertNotIn("user-b", history)

    def test_empty_history_is_reported(self):
        history = engine.respond(self.db, "تاریخچه", user_id="new-user")
        self.assertEqual(history, "هنوز گفتگویی در حافظه محلی ثبت نشده است.")


if __name__ == "__main__":
    unittest.main()
