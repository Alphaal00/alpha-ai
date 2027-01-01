"""HTTP server for ALPHA AI 6.0; uses only Python's standard library."""

import json
import os
import sqlite3
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import engine
import online_layer
import auth_service
import email_hook
import alpha_secure_store
from alpha_memory import AlphaMemory

UI_PATH = Path(__file__).with_name("ui_6.html")
LANDING_PATH = Path(__file__).with_name("download.html")
PRIVACY_PATH = Path(__file__).with_name("privacy.html")
APK_DOWNLOAD_URL = (
    "https://github.com/MohammadAmin00/alpha-ai/releases/latest/"
    "download/app-release.apk"
)
MAX_REQUEST_BYTES = 64 * 1024


def _json_bytes(payload):
    return json.dumps(payload, ensure_ascii=False).encode("utf-8")


class AlphaAIHandler(BaseHTTPRequestHandler):
    server_version = "ALPHA-AI/6.0"

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    def _send_json(self, status, payload):
        body = _json_bytes(payload)
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self):
        content_type = self.headers.get("Content-Type", "")
        if content_type.split(";", 1)[0].strip().lower() != "application/json":
            self._send_json(415, {"error": "Content-Type must be application/json."})
            return None
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            self._send_json(400, {"error": "A valid Content-Length is required."})
            return None
        if length < 0 or length > MAX_REQUEST_BYTES:
            self._send_json(413, {"error": "Request body is too large."})
            return None
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(400, {"error": "Request body must be valid JSON."})
            return None
        if not isinstance(payload, dict):
            self._send_json(400, {"error": "Request body must be a JSON object."})
            return None
        return payload

    def _bearer_token(self):
        scheme, separator, token = self.headers.get("Authorization", "").partition(" ")
        if not separator or scheme.lower() != "bearer" or not token.strip():
            raise auth_service.AuthError(401, "Sign in to continue.", "unauthorized")
        return token.strip()

    def _send_auth_error(self, error):
        self._send_json(
            error.status,
            {"error": str(error), "code": error.code},
        )

    def _client_ip(self):
        # Do not trust X-Forwarded-For; deployments behind a proxy must rate-limit
        # at the trusted proxy or configure a trusted client-address adapter.
        return self.client_address[0]

    def _handle_auth_post(self, path, payload):
        with closing(engine.connect_db()) as db:
            if path == "/auth/otp/send":
                self._send_json(200, auth_service.send_email_otp(
                    db, payload.get("email"), self._client_ip()
                ))
                return
            if path == "/auth/otp/verify":
                self._send_json(200, auth_service.verify_email_otp(
                    db, payload.get("email"), payload.get("token"), self._client_ip()
                ))
                return
            if path == "/auth/register":
                result = auth_service.register(
                    db, payload.get("email"), payload.get("password"), self._client_ip()
                )
                self._send_json(201, result)
                return
            if path == "/auth/login":
                result = auth_service.login(
                    db, payload.get("email"), payload.get("password"), self._client_ip()
                )
                self._send_json(200, result)
                return
            if path == "/auth/refresh":
                self._send_json(200, auth_service.refresh(payload.get("refresh_token")))
                return
            if path == "/auth/recover":
                self._send_json(
                    200,
                    auth_service.forgot_password(
                        db, payload.get("email"), self._client_ip()
                    ),
                )
                return
            if path == "/auth/resend-verification":
                self._send_json(
                    200,
                    auth_service.resend_verification(
                        db, payload.get("email"), self._client_ip()
                    ),
                )
                return
            if path == "/auth/verify":
                self._send_json(
                    200,
                    auth_service.verify_email(
                        db,
                        payload.get("token_hash"),
                        payload.get("type"),
                        self._client_ip(),
                    ),
                )
                return
            if path == "/auth/logout":
                self._send_json(200, auth_service.logout(self._bearer_token()))
                return
            if path == "/auth/profile":
                token = self._bearer_token()
                auth_service.authenticate(token)
                self._send_json(
                    200, {"user": auth_service.update_profile(token, payload.get("display_name"))}
                )
                return
            if path == "/auth/password":
                token = self._bearer_token()
                auth_service.authenticate(token)
                self._send_json(
                    200, auth_service.update_password(token, payload.get("password"))
                )
                return
        self._send_json(404, {"error": "Not found."})

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_HEAD(self):
        path = urlsplit(self.path).path
        if path in ("/download", "/about"):
            content = LANDING_PATH.read_bytes()
        elif path in ("/privacy", "/privacy-policy"):
            content = PRIVACY_PATH.read_bytes()
        elif path == "/download/apk":
            self.send_response(302)
            self.send_header("Location", APK_DOWNLOAD_URL)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        else:
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/":
            try:
                content = UI_PATH.read_bytes()
            except OSError:
                self._send_json(500, {"error": "The chat interface is unavailable."})
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
            return
        if path in ("/download", "/about"):
            try:
                content = LANDING_PATH.read_bytes()
            except OSError:
                self._send_json(500, {"error": "The download page is unavailable."})
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
            return
        if path in ("/privacy", "/privacy-policy"):
            try:
                content = PRIVACY_PATH.read_bytes()
            except OSError:
                self._send_json(500, {"error": "The privacy policy is unavailable."})
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
            return
        if path == "/download/apk":
            self.send_response(302)
            self.send_header("Location", APK_DOWNLOAD_URL)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if path == "/health":
            try:
                with closing(engine.connect_db()) as db:
                    engine.initialize_database(db)
                self._send_json(
                    200,
                    {
                        "engine": engine.ENGINE_NAME,
                        "status": "online" if engine.get_config()["model_ready"] else "degraded",
                        "core": engine.CORE_NAME,
                        "sqlite_memory": "ACTIVE",
                        "model": engine.get_config()["model"],
                        "model_ready": engine.get_config()["model_ready"],
                        "model_checkpoint": engine.get_config()["checkpoint"],
                        "inference_device": engine.get_config()["device"],
                        "model_reason": engine.get_config()["reason"],
                        "online_layer": online_layer.status(),
                    },
                )
            except sqlite3.Error:
                self._send_json(503, {"engine": engine.ENGINE_NAME, "status": "unhealthy"})
            return
        if path == "/secure-memory":
            try:
                token = self._bearer_token()
                user = auth_service.authenticate(token)
                memories = alpha_secure_store.list_memories(user["id"], token)
                self._send_json(200, {"memories": memories})
            except auth_service.AuthError as error:
                self._send_auth_error(error)
            except alpha_secure_store.SecureStoreError as error:
                self._send_json(503, {"error": str(error)})
            except (ValueError, sqlite3.Error):
                self._send_json(500, {"error": "Could not read encrypted ALPHA memory."})
            return
        if path == "/memory":
            try:
                user = auth_service.authenticate(self._bearer_token())
                query = parse_qs(urlsplit(self.path).query).get("q", [""])[0]
                memories = AlphaMemory(engine.DATABASE_PATH).recall(
                    query=query, user_id=user["id"], limit=50
                )
                self._send_json(200, {"memories": memories})
            except auth_service.AuthError as error:
                self._send_auth_error(error)
            except (sqlite3.Error, ValueError):
                self._send_json(500, {"error": "Could not read this account's memory."})
            return
        if path == "/auth/me":
            try:
                user = auth_service.authenticate(self._bearer_token())
                self._send_json(200, {"user": user})
            except auth_service.AuthError as error:
                self._send_auth_error(error)
            return
        self._send_json(404, {"error": "Not found."})

    def do_POST(self):
        path = urlsplit(self.path).path
        if path in ("/", "/hooks/send-email"):
            content_type = self.headers.get("Content-Type", "")
            if content_type.split(";", 1)[0].strip().lower() != "application/json":
                self._send_json(415, {"error": "Content-Type must be application/json."})
                return
            try:
                length = int(self.headers.get("Content-Length", ""))
            except ValueError:
                self._send_json(400, {"error": "A valid Content-Length is required."})
                return
            if length < 0 or length > email_hook.MAX_HOOK_BYTES:
                self._send_json(413, {"error": "Webhook body is too large."})
                return
            raw_body = self.rfile.read(length)
            try:
                result = email_hook.process_request(raw_body, self.headers)
            except email_hook.EmailHookError as error:
                self._send_json(error.status, {"error": str(error)})
                return
            self._send_json(200, result)
            return
        if path.startswith("/auth/"):
            payload = self._read_json_body()
            if payload is None:
                return
            try:
                self._handle_auth_post(path, payload)
            except auth_service.AuthError as error:
                self._send_auth_error(error)
            except sqlite3.Error:
                self._send_json(500, {"error": "Could not access authentication storage."})
            return
        if path == "/secure-memory":
            try:
                token = self._bearer_token()
                user = auth_service.authenticate(token)
                payload = self._read_json_body()
                if payload is None:
                    return
                memory_id = alpha_secure_store.save_memory(
                    user["id"], token, payload.get("content"),
                    payload.get("category", "general")
                )
                self._send_json(201, {"id": memory_id, "encrypted": True})
            except auth_service.AuthError as error:
                self._send_auth_error(error)
            except alpha_secure_store.SecureStoreError as error:
                self._send_json(503, {"error": str(error)})
            except (ValueError, TypeError) as error:
                self._send_json(400, {"error": str(error)})
            return
        if path in ("/memory", "/memory/clear"):
            try:
                user = auth_service.authenticate(self._bearer_token())
                if path == "/memory/clear":
                    removed = AlphaMemory(engine.DATABASE_PATH).forget_all(user_id=user["id"])
                    with closing(engine.connect_db()) as db:
                        engine.initialize_database(db)
                        db.execute("DELETE FROM notes WHERE user_id = ?", (user["id"],))
                        db.commit()
                    self._send_json(200, {"deleted": removed})
                    return
                payload = self._read_json_body()
                if payload is None:
                    return
                content = payload.get("content")
                if not isinstance(content, str) or not content.strip():
                    self._send_json(400, {"error": "A non-empty content string is required."})
                    return
                memory_id = AlphaMemory(engine.DATABASE_PATH).remember(
                    content,
                    user_id=user["id"],
                    category=payload.get("category", "general"),
                    source="user",
                    memory_key=payload.get("memory_key"),
                )
                self._send_json(201, {"id": memory_id})
            except auth_service.AuthError as error:
                self._send_auth_error(error)
            except (sqlite3.Error, ValueError, TypeError) as error:
                self._send_json(400, {"error": str(error)})
            return
        if path != "/chat":
            self._send_json(404, {"error": "Not found."})
            return
        payload = self._read_json_body()
        if payload is None:
            return
        if not isinstance(payload.get("message"), str):
            self._send_json(400, {"error": "JSON body must include a string message."})
            return
        if not payload["message"].strip():
            self._send_json(400, {"error": "Message must not be empty."})
            return
        try:
            user = auth_service.authenticate(self._bearer_token())
            with closing(engine.connect_db()) as db:
                reply = engine.respond(db, payload["message"], user_id=user["id"])
        except auth_service.AuthError as error:
            self._send_auth_error(error)
            return
        except engine.EngineError as error:
            self._send_json(502, {"error": str(error)})
            return
        except ValueError as error:
            self._send_json(400, {"error": str(error)})
            return
        except sqlite3.Error:
            self._send_json(500, {"error": "Could not access the conversation memory."})
            return
        self._send_json(200, {"engine": engine.ENGINE_NAME, "reply": reply})

    def do_DELETE(self):
        path = urlsplit(self.path).path
        if path == "/secure-memory" or path.startswith("/secure-memory/"):
            try:
                token = self._bearer_token()
                user = auth_service.authenticate(token)
                if path == "/secure-memory":
                    removed = alpha_secure_store.delete_all_memories(user["id"], token)
                    self._send_json(200, {"deleted": removed})
                    return
                memory_id = path.rsplit("/", 1)[-1]
                removed = alpha_secure_store.delete_memory(memory_id, user["id"], token)
                self._send_json(200 if removed else 404, {"deleted": removed})
            except auth_service.AuthError as error:
                self._send_auth_error(error)
            except alpha_secure_store.SecureStoreError as error:
                self._send_json(503, {"error": str(error)})
            except ValueError as error:
                self._send_json(400, {"error": str(error)})
            return
        if path != "/memory" and not path.startswith("/memory/"):
            self._send_json(404, {"error": "Not found."})
            return
        try:
            user = auth_service.authenticate(self._bearer_token())
            if path == "/memory":
                removed = AlphaMemory(engine.DATABASE_PATH).forget_all(user_id=user["id"])
                with closing(engine.connect_db()) as db:
                    engine.initialize_database(db)
                    db.execute("DELETE FROM notes WHERE user_id = ?", (user["id"],))
                    db.commit()
                self._send_json(200, {"deleted": removed})
                return
            memory_id = path.rsplit("/", 1)[-1]
            if not memory_id.isdigit():
                self._send_json(400, {"error": "Memory id must be numeric."})
                return
            removed = AlphaMemory(engine.DATABASE_PATH).forget(
                int(memory_id), user_id=user["id"]
            )
            self._send_json(200 if removed else 404, {"deleted": removed})
        except auth_service.AuthError as error:
            self._send_auth_error(error)
        except (sqlite3.Error, ValueError):
            self._send_json(500, {"error": "Could not update this account's memory."})

    def log_message(self, format_string, *args):
        super().log_message(format_string, *args)


class AlphaAIServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def main():
    port = int(os.environ.get("PORT", "8765"))
    with closing(engine.connect_db()) as db:
        engine.initialize_database(db)
        auth_service.initialize_auth_schema(db)
    server = AlphaAIServer(("0.0.0.0", port), AlphaAIHandler)
    print(f"{engine.ENGINE_NAME} listening on 0.0.0.0:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
