import unittest
from unittest.mock import patch
from io import BytesIO

import web_search


class WebSearchTests(unittest.TestCase):
    def test_extracts_public_result_and_unwraps_duckduckgo_redirect(self):
        html = b"""
        <a class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com%2Fpage">Example page</a>
        <a class="result__snippet">A short description</a>
        """
        response = BytesIO(html)
        response.status = 200
        with patch("web_search.urlopen", return_value=response):
            result = web_search.search_web("test query")
        self.assertIn("Example page", result)
        self.assertIn("A short description", result)
        self.assertIn("https://example.com/page", result)

    def test_rejects_empty_query(self):
        with self.assertRaises(ValueError):
            web_search.search_web("  ")

    def test_network_failure_is_reported_without_model_fallback(self):
        with patch("web_search.urlopen", side_effect=OSError("offline")):
            with self.assertRaises(RuntimeError):
                web_search.search_web("test")

if __name__ == "__main__":
    unittest.main()
