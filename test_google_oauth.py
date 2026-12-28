import os
import unittest
from unittest.mock import patch
import auth_service as auth


class GoogleOAuthTests(unittest.TestCase):
    @patch.dict(os.environ, {"SUPABASE_URL":"https://example.supabase.co", "SUPABASE_ANON_KEY":"public-test-key", "ALPHA_WEB_AUTH_REDIRECT_URL":"https://example.com/"})
    def test_authorize_uses_pkce(self):
        url = auth.google_authorize_url("A" * 43)["url"]
        self.assertIn("provider=google", url)
        self.assertIn("code_challenge_method=s256", url)
        self.assertIn("redirect_to=https%3A%2F%2Fexample.com%2F", url)

    def test_invalid_challenge(self):
        with self.assertRaises(auth.AuthError):
            auth.google_authorize_url("bad")

    @patch("auth_service._provider_request")
    def test_exchange(self, provider):
        provider.return_value = {"user":{"id":"u"}, "access_token":"a", "refresh_token":"r"}
        result = auth.google_exchange("code", "A"*64)
        self.assertEqual(result["session"]["access_token"], "a")
        provider.assert_called_once_with("/token?grant_type=pkce", {"auth_code":"code","code_verifier":"A"*64})

    @patch.dict(os.environ, {"SUPABASE_URL":"https://example.supabase.co", "SUPABASE_ANON_KEY":"public-test-key", "ALPHA_WEB_AUTH_REDIRECT_URL":"http://example.com/"})
    def test_insecure_callback_rejected(self):
        with self.assertRaises(auth.AuthError):
            auth.google_authorize_url("A"*43)

if __name__ == "__main__":
    unittest.main()
