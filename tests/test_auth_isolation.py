import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import engine


class UserMemoryIsolationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.memory_db = Path(self.temp.name) / "memory.sqlite"
        self.db = sqlite3.connect(":memory:")
        engine.initialize_database(self.db)
        self.generated_prompts = []

        def fake_generate(prompt):
            self.generated_prompts.append(prompt)
            return "پاسخ آزمایشی مدل ALPHA"

        self.generator = patch("engine.generate", side_effect=fake_generate)
        self.generator.start()
        self.database_path = patch("engine.DATABASE_PATH", self.memory_db)
        self.database_path.start()

    def tearDown(self):
        self.database_path.stop()
        self.generator.stop()
        self.db.close()
        self.temp.cleanup()

    def test_conversation_history_is_scoped_to_user(self):
        engine.respond(self.db, "اطلاعات محرمانه کاربر الف", "user-a")
        engine.respond(self.db, "اطلاعات محرمانه کاربر ب", "user-b")
        engine.respond(self.db, "ادامه گفتگوی الف", "user-a")

        prompt_for_a = self.generated_prompts[-1]
        self.assertIn("اطلاعات محرمانه کاربر الف", prompt_for_a)
        self.assertNotIn("اطلاعات محرمانه کاربر ب", prompt_for_a)
        rows_a = self.db.execute(
            "SELECT COUNT(*) FROM messages WHERE user_id = ?", ("user-a",)
        ).fetchone()[0]
        rows_b = self.db.execute(
            "SELECT COUNT(*) FROM messages WHERE user_id = ?", ("user-b",)
        ).fetchone()[0]
        self.assertEqual(rows_a, 4)
        self.assertEqual(rows_b, 2)

    def test_existing_database_migration_preserves_legacy_rows(self):
        legacy = sqlite3.connect(":memory:")
        legacy.executescript("""
            CREATE TABLE messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                role TEXT NOT NULL, content TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            INSERT INTO notes (content) VALUES ('legacy private note');
        """)
        engine.initialize_database(legacy)
        self.assertEqual(
            legacy.execute("SELECT user_id FROM notes").fetchone()[0], ""
        )
        with patch("engine.DATABASE_PATH", self.memory_db):
            engine.respond(legacy, "سلام", "user-a")
        self.assertEqual(
            legacy.execute("SELECT content FROM notes").fetchone()[0],
            "legacy private note",
        )
        legacy.close()


if __name__ == "__main__":
    unittest.main()
