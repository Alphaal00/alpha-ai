"""HTTP server for ALPHA AI 6.0; uses only Python's standard library."""

import json
import os
import sqlite3
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import engine

UI_PATH = Path(__file__).with_name("ui_6.html")
MAX_REQUEST_BYTES = 64 * 1024


def _json_bytes(payload):
    return json.dumps(payload, ensure_ascii=False).encode("utf-8")


class AlphaAIHandler(BaseHTTPRequestHandler):
    server_version = "ALPHA-AI/6.0"

    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    def _send_json(self, status, payload):
        body = _json_bytes(payload)
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Content-Length", "0")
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
        if path == "/health":
            try:
                with closing(engine.connect_db()) as db:
                    engine.initialize_database(db)
                    message_count = db.execute(
                        "SELECT COUNT(*) FROM messages"
                    ).fetchone()[0]
                self._send_json(
                    200,
                    {
                        "engine": engine.ENGINE_NAME,
                        "status": "online",
                        "core": "ALPHA CORE 6.0: ONLINE",
                        "sqlite_memory": "ACTIVE",
                        "model": engine.get_config()["model"],
                        "message_count": message_count,
                    },
                )
            except sqlite3.Error:
                self._send_json(503, {"engine": engine.ENGINE_NAME, "status": "unhealthy"})
            return
        self._send_json(404, {"error": "Not found."})

    def do_POST(self):
        if urlsplit(self.path).path != "/chat":
            self._send_json(404, {"error": "Not found."})
            return
        content_type = self.headers.get("Content-Type", "")
        if content_type.split(";", 1)[0].strip().lower() != "application/json":
            self._send_json(415, {"error": "Content-Type must be application/json."})
            return
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            self._send_json(400, {"error": "A valid Content-Length is required."})
            return
        if length < 0 or length > MAX_REQUEST_BYTES:
            self._send_json(413, {"error": "Request body is too large."})
            return
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(400, {"error": "Request body must be valid JSON."})
            return
        if not isinstance(payload, dict) or not isinstance(payload.get("message"), str):
            self._send_json(400, {"error": "JSON body must include a string message."})
            return
        if not payload["message"].strip():
            self._send_json(400, {"error": "Message must not be empty."})
            return
        try:
            with closing(engine.connect_db()) as db:
                reply = engine.respond(db, payload["message"])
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

    def log_message(self, format_string, *args):
        super().log_message(format_string, *args)


class AlphaAIServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def main():
    port = int(os.environ.get("PORT", "8765"))
    with closing(engine.connect_db()) as db:
        engine.initialize_database(db)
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
