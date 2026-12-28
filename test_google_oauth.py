"""Regression tests for the email OTP primary sign-in flow."""
import sqlite3
import unittest
from unittest.mock import patch

import auth_service


class EmailOTPPrimaryTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")

    def tearDown(self):
        self.db.close()

    @patch("auth_service._provider_request")
    def test_send_uses_supabase_email_otp_endpoint(self, provider):
        provider.return_value = {}
        result = auth_service.send_email_otp(
            self.db, "Person@example.com", "127.0.0.1"
        )
        self.assertTrue(result["sent"])
        provider.assert_called_once_with(
            "/otp", {"email": "person@example.com", "create_user": True}
        )

    @patch("auth_service._provider_request")
    def test_verify_uses_email_otp_type(self, provider):
        provider.return_value = {
            "user": {
                "id": "person",
                "email": "person@example.com",
                "email_confirmed_at": "2026-12-28T00:00:00Z",
            },
            "access_token": "access",
            "refresh_token": "refresh",
        }
        result = auth_service.verify_email_otp(
            self.db, "person@example.com", "654321", "127.0.0.1"
        )
        self.assertEqual(result["session"]["access_token"], "access")
        provider.assert_called_once_with(
            "/verify",
            {"email": "person@example.com", "token": "654321", "type": "email"},
        )

    def test_google_oauth_is_not_exposed(self):
        self.assertFalse(hasattr(auth_service, "google_authorize_url"))
        self.assertFalse(hasattr(auth_service, "google_exchange"))


if __name__ == "__main__":
    unittest.main()
