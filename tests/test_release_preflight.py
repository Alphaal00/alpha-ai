import json
import sys
import unittest
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".github" / "scripts"))

from release_preflight import (  # noqa: E402
    REQUIRED_SECRETS,
    HTTPSOnlyRedirectHandler,
    PreflightError,
    check_backend,
    missing_secrets,
    validate_api_base_url,
    verify_health_payload,
)


class FakeResponse:
    def __init__(self, status, body):
        self.status = status
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self, _limit):
        return self.body


class ReleasePreflightTests(unittest.TestCase):
    def test_reports_all_missing_secret_names(self):
        self.assertEqual(missing_secrets({}), list(REQUIRED_SECRETS))

    def test_accepts_secure_public_base_url_and_removes_trailing_slash(self):
        self.assertEqual(
            validate_api_base_url("https://api.example.test/"),
            "https://api.example.test",
        )

    def test_rejects_http_and_embedded_credentials(self):
        for url in (
            "http://api.example.test",
            "https://user:pass@api.example.test",
            "https://api.example.test/chat",
            "https://api.example.test/health",
            "https://api.example.test/api/v1",
            "https://api.example.test?debug=1",
        ):
            with self.subTest(url=url), self.assertRaises(PreflightError):
                validate_api_base_url(url)

    def test_rejects_https_health_redirect_to_http(self):
        handler = HTTPSOnlyRedirectHandler()
        request = urllib.request.Request("https://api.example.test/health")
        with self.assertRaises(PreflightError):
            handler.redirect_request(
                request, None, 302, "Found", {}, "http://api.example.test/health"
            )

    def test_requires_the_expected_online_health_response(self):
        verify_health_payload(
            200,
            json.dumps({"engine": "ALPHA AI 6.0", "status": "online"}).encode(),
        )
        with self.assertRaises(PreflightError):
            verify_health_payload(
                200,
                json.dumps({"engine": "ALPHA AI 6.0", "status": "offline"}).encode(),
            )

    def test_checks_health_without_exposing_url(self):
        calls = []

        def opener(request, timeout):
            calls.append((request.full_url, timeout))
            return FakeResponse(
                200,
                b'{"engine":"ALPHA AI 6.0","status":"online"}',
            )

        check_backend("https://api.example.test/", opener=opener)
        self.assertEqual(
            calls,
            [("https://api.example.test/health", 20)],
        )


if __name__ == "__main__":
    unittest.main()
