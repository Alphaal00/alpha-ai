import sqlite3
import unittest

import engine


class UserMemoryIsolationTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        engine.initialize_database(self.db)

    def tearDown(self):
        self.db.close()

    def test_notes_and_message_counts_are_scoped_to_user(self):
        self.assertEqual(
            engine.respond(self.db, "یادداشت خصوصی الف", "user-a"),
            "یادداشت در حافظه SQLite محلی ذخیره شد.",
        )
        self.assertEqual(
            engine.respond(self.db, "یادداشت خصوصی ب", "user-b"),
            "یادداشت در حافظه SQLite محلی ذخیره شد.",
        )

        self.assertIn("خصوصی الف", engine.respond(self.db, "حافظه", "user-a"))
        self.assertNotIn("خصوصی ب", engine.respond(self.db, "حافظه", "user-a"))
        self.assertIn("خصوصی ب", engine.respond(self.db, "حافظه", "user-b"))
        self.assertNotIn("خصوصی الف", engine.respond(self.db, "حافظه", "user-b"))

        status_a = engine.respond(self.db, "وضعیت", "user-a")
        status_b = engine.respond(self.db, "وضعیت", "user-b")
        self.assertIn("TOTAL MESSAGES: 7", status_a)
        self.assertIn("TOTAL MESSAGES: 7", status_b)

    def test_existing_database_migration_keeps_legacy_rows_unassigned(self):
        legacy = sqlite3.connect(":memory:")
        legacy.executescript(
            """
            CREATE TABLE messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            INSERT INTO notes (content) VALUES ('legacy private note');
            """
        )
        engine.initialize_database(legacy)
        self.assertEqual(
            legacy.execute("SELECT user_id FROM notes").fetchone()[0],
            "",
        )
        self.assertNotIn("legacy private note", engine.respond(legacy, "حافظه", "user-a"))
        legacy.close()


if __name__ == "__main__":
    unittest.main()
