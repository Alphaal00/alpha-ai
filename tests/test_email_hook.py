import base64
import hashlib
import hmac
import json
import os
import time
import unittest
from unittest.mock import patch

import email_hook


class EmailHookTests(unittest.TestCase):
    def setUp(self):
        self.secret_bytes = b"alpha-test-hook-secret-32-bytes!!"
        self.secret = "v1,whsec_" + base64.b64encode(self.secret_bytes).decode("ascii")
        self.env = patch.dict(os.environ, {
            "SEND_EMAIL_HOOK_SECRET": self.secret,
            "RESEND_API_KEY": "re_test",
            "ALPHA_EMAIL_FROM": "ALPHA AI <auth@example.com>",
        })
        self.env.start()
        self.addCleanup(self.env.stop)

    def _signed_headers(self, body):
        webhook_id = "msg_test_123"
        timestamp = str(int(time.time()))
        signed = webhook_id.encode() + b"." + timestamp.encode() + b"." + body
        signature = base64.b64encode(
            hmac.new(self.secret_bytes, signed, hashlib.sha256).digest()
        ).decode("ascii")
        return {
            "webhook-id": webhook_id,
            "webhook-timestamp": timestamp,
            "webhook-signature": "v1," + signature,
        }

    def _payload(self):
        return {
            "user": {"email": "user@example.com"},
            "email_data": {
                "email_action_type": "signup",
                "token_hash": "opaque-token-hash",
                "redirect_to": "alphaai://auth-callback",
                "site_url": "https://example.supabase.co",
            },
        }

    def test_valid_signature_is_accepted(self):
        body = json.dumps(self._payload()).encode()
        self.assertTrue(email_hook.verify_signature(body, self._signed_headers(body)))

    def test_tampered_body_is_rejected(self):
        body = json.dumps(self._payload()).encode()
        headers = self._signed_headers(body)
        with self.assertRaises(email_hook.EmailHookError) as raised:
            email_hook.verify_signature(body + b" ", headers)
        self.assertEqual(raised.exception.status, 401)

    def test_expired_timestamp_is_rejected(self):
        body = json.dumps(self._payload()).encode()
        headers = self._signed_headers(body)
        headers["webhook-timestamp"] = str(int(time.time()) - 1000)
        with self.assertRaises(email_hook.EmailHookError):
            email_hook.verify_signature(body, headers)

    def test_signup_template_uses_supabase_verify_endpoint_and_persian_subject(self):
        recipient, subject, body = email_hook._email_content(self._payload())
        self.assertEqual(recipient, "user@example.com")
        self.assertIn("تأیید ایمیل", subject)
        self.assertIn("https://example.supabase.co/auth/v1/verify?", body)
        self.assertIn("alphaai%3A%2F%2Fauth-callback", body)

    def test_recovery_template_has_recovery_subject(self):
        payload = self._payload()
        payload["email_data"]["email_action_type"] = "recovery"
        _, subject, body = email_hook._email_content(payload)
        self.assertIn("بازیابی رمز عبور", subject)
        self.assertIn("بازیابی رمز عبور", body)

    def test_unknown_action_is_rejected(self):
        payload = self._payload()
        payload["email_data"]["email_action_type"] = "unknown"
        with self.assertRaises(email_hook.EmailHookError):
            email_hook._email_content(payload)

    def test_process_sends_only_after_signature_verification(self):
        body = json.dumps(self._payload()).encode()
        with patch.object(email_hook, "send_with_resend") as send:
            result = email_hook.process_request(body, self._signed_headers(body))
        self.assertEqual(result, {"ok": True})
        send.assert_called_once()
        self.assertEqual(send.call_args.args[0], "user@example.com")


if __name__ == "__main__":
    unittest.main()
