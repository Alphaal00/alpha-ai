import unittest
from unittest.mock import patch

import engine


class FakeCloudMemory:
    def __init__(self):
        self.rows = []

    def append_message(self, user_id, role, content):
        self.rows.append({"user_id": user_id, "role": role, "content": content})

    def history(self, user_id, limit=12):
        return [
            {"role": row["role"], "content": row["content"]}
            for row in self.rows if row["user_id"] == user_id
        ][-limit:]

    def recall(self, user_id, query_text, limit=8):
        return []


class OnlineEngineTests(unittest.TestCase):
    def test_chat_uses_cloud_history_and_never_creates_local_memory(self):
        cloud = FakeCloudMemory()
        with patch.object(engine, "CloudMemory", return_value=cloud), \
             patch.object(engine, "generate", return_value="پاسخ اختصاصی ALPHA"), \
             patch.object(
                 engine.alpha_agent, "run_agent",
                 side_effect=lambda goal, context, generate_fn, search_fn: generate_fn(context),
             ):
            reply = engine.respond(None, "سلام", "user-a")
        self.assertEqual(reply, "پاسخ اختصاصی ALPHA")
        self.assertEqual([row["role"] for row in cloud.rows], ["user", "assistant"])
        self.assertTrue(all(row["user_id"] == "user-a" for row in cloud.rows))

    def test_user_histories_are_isolated_in_cloud_context(self):
        cloud = FakeCloudMemory()
        with patch.object(engine, "CloudMemory", return_value=cloud), \
             patch.object(engine, "generate", side_effect=["پاسخ الف", "پاسخ ب"]), \
             patch.object(
                 engine.alpha_agent, "run_agent",
                 side_effect=lambda goal, context, generate_fn, search_fn: generate_fn(context),
             ):
            engine.respond(None, "محرمانه الف", "user-a")
            engine.respond(None, "محرمانه ب", "user-b")
        self.assertEqual(len(cloud.history("user-a")), 2)
        self.assertEqual(len(cloud.history("user-b")), 2)
        self.assertNotIn("محرمانه ب", str(cloud.history("user-a")))
        self.assertNotIn("محرمانه الف", str(cloud.history("user-b")))

    def test_missing_user_id_is_rejected(self):
        with self.assertRaises(ValueError):
            engine.respond(None, "سلام", "")

    def test_local_database_initialization_is_noop(self):
        import sqlite3
        db = sqlite3.connect(":memory:")
        engine.initialize_database(db)
        tables = db.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
        self.assertEqual(tables, [])
        db.close()


if __name__ == "__main__":
    unittest.main()
