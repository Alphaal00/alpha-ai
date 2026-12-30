import sqlite3
import unittest
from unittest.mock import patch

import auth_service


class AuthServiceTests(unittest.TestCase):
    class FakeRateLimiter:
        def __init__(self):
            self.counts = {}
        def check(self, fingerprint, action, window_start, maximum):
            key = (fingerprint, action)
            current = self.counts.get(key, 0)
            if current >= maximum:
                return False
            self.counts[key] = current + 1
            return True

    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.rate_limiter = self.FakeRateLimiter()
        self.rate_limit_patch = patch.object(
            auth_service, "CloudRateLimiter", return_value=self.rate_limiter
        )
        self.rate_limit_patch.start()

    def tearDown(self):
        self.rate_limit_patch.stop()
        self.db.close()

    def test_email_validation_normalizes_and_rejects_invalid_addresses(self):
        self.assertEqual(auth_service.normalize_email("  User@Example.com "), "user@example.com")
        for email in ("", "not-an-email", "a b@example.com", None):
            with self.subTest(email=email), self.assertRaises(auth_service.AuthError):
                auth_service.normalize_email(email)

    def test_password_policy_requires_length_and_character_classes(self):
        auth_service.validate_password("StrongPassword7!")
        for password in ("short", "alllowercase123!", "ALLUPPERCASE123!"):
            with self.subTest(password=password), self.assertRaises(auth_service.AuthError):
                auth_service.validate_password(password)

    @patch.dict(
        "os.environ",
        {"ALPHA_OWNER_EMAIL": "  SmHmDaMyN355@Gmail.com  "},
    )
    def test_only_confirmed_matching_email_is_marked_as_owner(self):
        owner = auth_service._safe_user(
            {
                "id": "owner-id",
                "email": "smhmdamyn355@gmail.com",
                "email_confirmed_at": "2026-01-01T00:00:00Z",
            }
        )
        unconfirmed = auth_service._safe_user(
            {
                "id": "unconfirmed-id",
                "email": "smhmdamyn355@gmail.com",
                "email_confirmed_at": None,
            }
        )
        other_user = auth_service._safe_user(
            {
                "id": "other-id",
                "email": "someone@example.com",
                "email_confirmed_at": "2026-01-01T00:00:00Z",
            }
        )

        self.assertTrue(owner["is_owner"])
        self.assertFalse(unconfirmed["is_owner"])
        self.assertFalse(other_user["is_owner"])

    @patch.dict("os.environ", {"ALPHA_OWNER_EMAIL": "invalid-email"})
    def test_invalid_configured_owner_email_fails_auth_response(self):
        with self.assertRaises(auth_service.AuthError) as raised:
            auth_service._safe_user({"email": "user@example.com"})
        self.assertEqual(raised.exception.status, 503)
        self.assertEqual(raised.exception.code, "auth_not_configured")

    @patch.dict("os.environ", {"SUPABASE_AUTH_REDIRECT_URL": "alphaai://auth-callback"})
    @patch("auth_service._provider_request")
    def test_registration_normalizes_email_and_returns_verification_state(self, provider):
        provider.return_value = {
            "id": "user-a",
            "email": "user@example.com",
            "email_confirmed_at": None,
        }
        response = auth_service.register(
            self.db, " User@Example.com ", "StrongPassword7!", "127.0.0.1"
        )
        path, payload = provider.call_args.args
        self.assertEqual(path, "/signup?redirect_to=alphaai%3A%2F%2Fauth-callback")
        self.assertEqual(payload["email"], "user@example.com")
        self.assertEqual(response["user"]["id"], "user-a")
        self.assertFalse(response["user"]["email_confirmed"])
        self.assertIsNone(response["session"])

    @patch("auth_service._provider_request")
    def test_duplicate_registration_is_reported_as_generic_rejection(self, provider):
        provider.side_effect = auth_service.AuthError(
            400, "The authentication request could not be completed.", "auth_rejected"
        )
        with self.assertRaises(auth_service.AuthError) as raised:
            auth_service.register(
                self.db, "user@example.com", "StrongPassword7!", "127.0.0.1"
            )
        self.assertEqual(raised.exception.code, "auth_rejected")
        self.assertNotIn("exists", str(raised.exception).lower())

    @patch("auth_service._provider_request")
    def test_email_otp_send_and_verify_returns_session(self, provider):
        provider.side_effect = [
            {},
            {
                "user": {
                    "id": "otp-user",
                    "email": "user@example.com",
                    "email_confirmed_at": "2026-12-28T00:00:00Z",
                },
                "access_token": "otp-access",
                "refresh_token": "otp-refresh",
            },
        ]
        sent = auth_service.send_email_otp(
            self.db, " User@Example.com ", "127.0.0.1"
        )
        self.assertTrue(sent["sent"])
        self.assertEqual(provider.call_args_list[0].args[0], "/otp")
        self.assertEqual(provider.call_args_list[0].args[1], {
            "email": "user@example.com", "create_user": True
        })
        result = auth_service.verify_email_otp(
            self.db, "USER@example.com", "123456", "127.0.0.1"
        )
        self.assertEqual(result["session"]["access_token"], "otp-access")
        self.assertEqual(provider.call_args_list[1].args[0], "/verify")
        self.assertEqual(provider.call_args_list[1].args[1], {
            "email": "user@example.com", "token": "123456", "type": "email"
        })

    def test_email_otp_rejects_non_six_digit_codes(self):
        with self.assertRaises(auth_service.AuthError) as raised:
            auth_service.verify_email_otp(
                self.db, "user@example.com", "12ab", "127.0.0.1"
            )
        self.assertEqual(raised.exception.code, "invalid_otp")

    @patch("auth_service._provider_request")
    def test_login_returns_tokens_and_rejects_bad_password(self, provider):
        provider.return_value = {
            "user": {
                "id": "user-a",
                "email": "user@example.com",
                "email_confirmed_at": "2026-01-01T00:00:00Z",
            },
            "access_token": "access",
            "refresh_token": "refresh",
        }
        result = auth_service.login(self.db, "USER@example.com", "password", "127.0.0.1")
        self.assertEqual(result["session"]["access_token"], "access")
        provider.side_effect = auth_service.AuthError(
            401, "Email or password is incorrect.", "unauthorized"
        )
        with self.assertRaises(auth_service.AuthError) as raised:
            auth_service.login(self.db, "user@example.com", "wrong", "127.0.0.1")
        self.assertEqual(raised.exception.status, 401)

    @patch("auth_service.CloudRateLimiter")
    @patch("auth_service._provider_request")
    def test_login_rate_limit_caps_repeated_attempts(self, provider, limiter_class):
        class FakeLimiter:
            def __init__(self):
                self.counts = {}
            def check(self, fingerprint, action, window_start, maximum):
                key = (fingerprint, action)
                current = self.counts.get(key, 0)
                if current >= maximum:
                    return False
                self.counts[key] = current + 1
                return True
        limiter_class.return_value = FakeLimiter()
        provider.return_value = {
            "user": {
                "id": "user-a",
                "email": "user@example.com",
                "email_confirmed_at": "verified",
            },
            "access_token": "access",
            "refresh_token": "refresh",
        }
        for _ in range(auth_service.RATE_ACCOUNT_MAX):
            auth_service.login(self.db, "user@example.com", "password", "127.0.0.1")
        with self.assertRaises(auth_service.AuthError) as raised:
            auth_service.login(self.db, "user@example.com", "password", "127.0.0.1")
        self.assertEqual(raised.exception.status, 429)
        self.assertEqual(provider.call_count, auth_service.RATE_ACCOUNT_MAX)

    @patch("auth_service._provider_request")
    def test_recovery_verification_refresh_and_logout(self, provider):
        provider.return_value = {}
        result = auth_service.forgot_password(
            self.db, "user@example.com", "127.0.0.1"
        )
        self.assertIn("If the account exists", result["message"])
        provider.return_value = {
            "user": {
                "id": "user-a",
                "email": "user@example.com",
                "email_confirmed_at": "verified",
            },
            "access_token": "new-access",
            "refresh_token": "new-refresh",
        }
        tokens = auth_service.verify_email(
            self.db, "single-use-token", "recovery", "127.0.0.1"
        )
        self.assertEqual(tokens["session"]["refresh_token"], "new-refresh")
        provider.return_value = {"logged_out": True}
        self.assertTrue(auth_service.logout("access-token")["logged_out"])
        self.assertEqual(provider.call_args.args[0], "/logout?scope=local")

    def test_rejects_unknown_verification_type(self):
        with self.assertRaises(auth_service.AuthError):
            auth_service.verify_email(self.db, "token", "admin", "127.0.0.1")


if __name__ == "__main__":
    unittest.main()
