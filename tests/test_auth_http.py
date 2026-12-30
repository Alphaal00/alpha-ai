import json
import threading
from contextlib import closing
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener, urlopen

import auth_service
import engine
import server


class AuthHTTPTests(unittest.TestCase):
    class NoRedirect(HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None

    def setUp(self):
        self.temp_db = Path("/tmp") / f"alpha-auth-http-{threading.get_ident()}.db"
        self.temp_db.unlink(missing_ok=True)
        self.previous_db = engine.DATABASE_PATH
        engine.DATABASE_PATH = self.temp_db
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.AlphaAIHandler)
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.httpd.server_port}"

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join()
        engine.DATABASE_PATH = self.previous_db
        self.temp_db.unlink(missing_ok=True)
        Path(str(self.temp_db) + "-wal").unlink(missing_ok=True)
        Path(str(self.temp_db) + "-shm").unlink(missing_ok=True)

    def _post(self, path, payload, token=None):
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        request = Request(
            self.base + path,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        return urlopen(request)

    def test_chat_rejects_unauthenticated_requests_without_saving(self):
        with self.assertRaises(HTTPError) as raised:
            self._post("/chat", {"message": "hello"})
        self.assertEqual(raised.exception.code, 401)
        with closing(engine.connect_db()) as db:
            engine.initialize_database(db)
            tables = {
                row[0] for row in db.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
            self.assertNotIn("messages", tables)
            self.assertNotIn("notes", tables)

    def test_chat_uses_cloud_model_for_each_verified_user(self):
        class FakeCloud:
            def __init__(self):
                self.rows = []
            def append_message(self, user_id, role, content):
                self.rows.append((user_id, role, content))
            def history(self, user_id, limit=12):
                return [
                    {"role": role, "content": content}
                    for owner, role, content in self.rows if owner == user_id
                ][-limit:]
            def recall(self, user_id, query_text, limit=8):
                return []

        cloud = FakeCloud()
        with patch.object(
            auth_service, "authenticate",
            side_effect=[
                {"id": "user-a", "email_confirmed": True},
                {"id": "user-b", "email_confirmed": True},
            ],
        ), patch.object(engine, "CloudMemory", return_value=cloud), \
             patch.object(engine, "generate", side_effect=["پاسخ الف", "پاسخ ب"]):
            with self._post("/chat", {"message": "پیام الف"}, "token-a") as response:
                self.assertEqual(json.load(response)["reply"], "پاسخ الف")
            with self._post("/chat", {"message": "پیام ب"}, "token-b") as response:
                self.assertEqual(json.load(response)["reply"], "پاسخ ب")

        self.assertEqual(len(cloud.history("user-a")), 2)
        self.assertEqual(len(cloud.history("user-b")), 2)
        self.assertNotIn("پیام ب", str(cloud.history("user-a")))
        self.assertNotIn("پیام الف", str(cloud.history("user-b")))

    def test_auth_me_requires_bearer_token(self):
        with self.assertRaises(HTTPError) as raised:
            urlopen(self.base + "/auth/me")
        self.assertEqual(raised.exception.code, 401)

    def test_email_otp_routes_send_and_verify(self):
        sent = {"sent": True}
        verified = {
            "user": {"id": "otp-user", "email": "test@example.com"},
            "session": {"access_token": "a", "refresh_token": "r"},
        }
        with patch.object(auth_service, "send_email_otp", return_value=sent) as send:
            with self._post("/auth/otp/send", {"email": "test@example.com"}) as response:
                self.assertEqual(json.load(response), sent)
        send.assert_called_once()
        with patch.object(auth_service, "verify_email_otp", return_value=verified) as verify:
            with self._post("/auth/otp/verify", {
                "email": "test@example.com", "token": "123456"
            }) as response:
                self.assertEqual(json.load(response), verified)
        verify.assert_called_once()

    def test_login_endpoint_returns_session_from_auth_service(self):
        session = {
            "user": {"id": "test-user", "email": "test@example.com"},
            "session": {"access_token": "access", "refresh_token": "refresh"},
        }
        with patch.object(auth_service, "login", return_value=session):
            with self._post(
                "/auth/login",
                {"email": "test@example.com", "password": "test-password"},
            ) as response:
                self.assertEqual(response.status, 200)
                self.assertEqual(json.load(response), session)

    def test_failed_login_returns_auth_error_code(self):
        with patch.object(
            auth_service,
            "login",
            side_effect=auth_service.AuthError(401, "invalid", "unauthorized"),
        ):
            with self.assertRaises(HTTPError) as raised:
                self._post(
                    "/auth/login",
                    {"email": "test@example.com", "password": "wrong"},
                )
        self.assertEqual(raised.exception.code, 401)
        self.assertEqual(json.load(raised.exception)["code"], "unauthorized")

    def test_logout_passes_bearer_token_to_auth_service(self):
        with patch.object(
            auth_service, "logout", return_value={"logged_out": True}
        ) as logout:
            with self._post("/auth/logout", {}, "test-access-token") as response:
                self.assertEqual(json.load(response), {"logged_out": True})
        logout.assert_called_once_with("test-access-token")

    def test_api_does_not_allow_arbitrary_cross_origin_access(self):
        request = Request(self.base + "/health", headers={"Origin": "https://attacker.example"})
        with patch.object(engine, "get_config", return_value={
            "model_ready": True, "model": "ALPHA-LM", "mode": "online",
            "memory": "SUPABASE_CLOUD", "reason": None,
        }):
            with urlopen(request) as response:
                self.assertNotIn("Access-Control-Allow-Origin", response.headers)

    def test_root_serves_persian_login_and_logout_ui(self):
        with urlopen(self.base + "/") as response:
            page = response.read().decode("utf-8")
        self.assertIn('<html lang="fa" dir="rtl">', page)
        self.assertIn('id="login-form"', page)
        self.assertIn('id="logout"', page)
        self.assertIn('"/auth/otp/send"', page)
        self.assertIn('"/auth/otp/verify"', page)
        self.assertNotIn("google-button", page)
        self.assertNotIn("/auth/google/", page)
        self.assertIn('"/auth/login"', page)
        self.assertIn('"/auth/logout"', page)
        self.assertIn("sessionStorage", page)

    def test_download_page_is_available(self):
        with urlopen(self.base + "/download") as response:
            content = response.read().decode("utf-8")
            self.assertEqual(response.status, 200)
            self.assertIn("دانلود نسخه Android", content)
            self.assertIn('href="/download/apk"', content)

    def test_privacy_page_is_available(self):
        with urlopen(self.base + "/privacy") as response:
            content = response.read().decode("utf-8")
            self.assertEqual(response.status, 200)
            self.assertIn("سیاست حریم خصوصی", content)
            self.assertIn("محمدامین صادقی", content)
            self.assertIn("smhmdamyn355@gmail.com", content)
            self.assertIn("https://alpha-ai.com/privacy", content)

    def test_download_page_supports_head_requests(self):
        request = Request(self.base + "/download", method="HEAD")
        with urlopen(request) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(response.read(), b"")

    def test_apk_download_redirects_to_latest_github_release(self):
        opener = build_opener(self.NoRedirect())
        with self.assertRaises(HTTPError) as raised:
            opener.open(self.base + "/download/apk")
        self.assertEqual(raised.exception.code, 302)
        self.assertEqual(
            raised.exception.headers["Location"],
            "https://github.com/MohammadAmin00/alpha-ai/releases/latest/download/app-release.apk",
        )


if __name__ == "__main__":
    unittest.main()
