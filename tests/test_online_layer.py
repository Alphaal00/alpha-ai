import sqlite3
import unittest
from unittest.mock import patch

import engine
import online_layer


class OnlineLayerTests(unittest.TestCase):
    def test_status_is_separate_and_does_not_probe_network(self):
        state = online_layer.status()
        self.assertTrue(state["enabled"])
        self.assertTrue(state["requires_internet"])
        self.assertFalse(state["external_ai_model"])
        self.assertFalse(state["shares_chat_history"])
        self.assertFalse(state["shares_local_memory"])

    def test_search_normalizes_query_and_delegates_only_query(self):
        with patch("online_layer._search_web", return_value="web result") as search:
            result = online_layer.search_web("  آخرین   خبرها  ")
        self.assertEqual(result, "web result")
        search.assert_called_once_with("آخرین خبرها")

    def test_search_caps_query_length(self):
        with patch("online_layer._search_web", return_value="ok") as search:
            online_layer.search_web("x" * (online_layer.MAX_QUERY_CHARS + 30))
        self.assertEqual(len(search.call_args.args[0]), online_layer.MAX_QUERY_CHARS)

    def test_network_failure_is_isolated_as_online_layer_error(self):
        with patch("online_layer._search_web", side_effect=RuntimeError("offline")):
            with self.assertRaises(online_layer.OnlineLayerError):
                online_layer.search_web("test")

    def test_engine_keeps_local_core_and_uses_online_layer_only_for_explicit_search(self):
        db = sqlite3.connect(":memory:")
        try:
            local_reply = engine.respond(db, "سلام", user_id="test")
            self.assertIn("ALPHA CORE", local_reply)
            with patch("online_layer.search_web", return_value="نتیجه وب") as search:
                online_reply = engine.respond(db, "جستجو: آب و هوا", user_id="test")
            self.assertEqual(online_reply, "نتیجه وب")
            search.assert_called_once_with("آب و هوا")
        finally:
            db.close()


if __name__ == "__main__":
    unittest.main()
