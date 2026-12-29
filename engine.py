"""Conversation engine and SQLite-backed memory for ALPHA AI 6.0."""

import json
import os
import sqlite3
import urllib.error
import urllib.request
from pathlib import Path

ENGINE_NAME = "ALPHA AI 6.0"
CORE_NAME = "ALPHA CORE 6.0"
DEFAULT_MODEL = "openai/gpt-oss-20b"
API_URL = "https://api.groq.com/openai/v1/chat/completions"
DATABASE_PATH = Path(__file__).with_name("alpha_memory.db")
ENV_PATH = Path(__file__).with_name(".env")
SYSTEM_PROMPT = (
    "You are ALPHA AI 6.0, powered by ALPHA CORE 6.0 and created by "
    "Mohammadamin. You are an independent software assistant, precise, "
    "friendly, and thoughtful. Automatically detect the language of each user "
    "message and reply in that language, including Persian, English, Arabic, "
    "German, French, Spanish, Turkish, and Chinese. If the user explicitly "
    "requests a language, honor that request. For ambiguous messages, use "
    "the language of the conversation; default to Persian only when no language "
    "can be determined. Be clear about uncertainty "
    "and never claim to have capabilities you do not have."
)


class EngineError(RuntimeError):
    """An actionable configuration or upstream-provider error."""


def _load_dotenv():
    if not ENV_PATH.is_file():
        return
    for raw_line in ENV_PATH.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        key, separator, value = line.partition("=")
        key = key.strip()
        if not separator or not key or key in os.environ:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        os.environ[key] = value


def get_config():
    _load_dotenv()
    mode = os.environ.get("ALPHA_MODE", "offline").strip().lower()
    return {
        "mode": "online" if mode == "online" else "offline",
        "api_key": os.environ.get("GROQ_API_KEY", "").strip(),
        "model": os.environ.get("GROQ_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL,
    }


def connect_db(path=None):
    if path is None:
        path = DATABASE_PATH
    db = sqlite3.connect(path, timeout=10)
    db.execute("PRAGMA busy_timeout = 10000")
    return db


def initialize_database(db):
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
            content TEXT NOT NULL,
            user_id TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            content TEXT NOT NULL,
            user_id TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        """
    )
    for table in ("messages", "notes"):
        columns = {
            row[1] for row in db.execute(f"PRAGMA table_info({table})").fetchall()
        }
        if "user_id" not in columns:
            db.execute(
                f"ALTER TABLE {table} ADD COLUMN user_id TEXT NOT NULL DEFAULT ''"
            )
        db.execute(
            f"CREATE INDEX IF NOT EXISTS idx_{table}_user_id_id "
            f"ON {table} (user_id, id)"
        )
    db.commit()


def _save_message(db, role, content, user_id):
    db.execute(
        "INSERT INTO messages (role, content, user_id) VALUES (?, ?, ?)",
        (role, content, user_id),
    )


def _status(db, model, user_id, mode="offline"):
    total = db.execute(
        "SELECT COUNT(*) FROM messages WHERE user_id = ?", (user_id,)
    ).fetchone()[0]
    model_line = f"MODEL: {model}" if mode == "online" else "MODEL: LOCAL NEURAL CORE"
    return (
        f"{CORE_NAME}: ONLINE\n"
        "SQLITE MEMORY: ACTIVE\n"
        f"MODE: {mode.upper()}\n"
        f"{model_line}\n"
        f"TOTAL MESSAGES: {total}"
    )


def _local_reply(db, message, model, user_id, mode):
    if message == "حافظه":
        rows = db.execute(
            "SELECT content FROM notes WHERE user_id = ? ORDER BY id DESC LIMIT 10",
            (user_id,),
        ).fetchall()
        if not rows:
            return "هنوز یادداشتی ذخیره نشده است."
        return "یادداشت‌های اخیر:\n" + "\n".join(
            f"{index}. {row[0]}" for index, row in enumerate(rows, start=1)
        )
    if message == "وضعیت":
        return _status(db, model, user_id, mode)
    prefix = "یادداشت "
    if message.startswith(prefix):
        note = message[len(prefix):].strip()
        if not note:
            return "متن یادداشت خالی است. بعد از «یادداشت» متن موردنظر را بنویسید."
        db.execute(
            "INSERT INTO notes (content, user_id) VALUES (?, ?)",
            (note, user_id),
        )
        return "یادداشت ذخیره شد."
    return None


def _request_completion(api_key, model, messages):
    payload = json.dumps(
        {"model": model, "messages": messages},
        ensure_ascii=False,
    ).encode("utf-8")
    request = urllib.request.Request(
        API_URL,
        data=payload,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            result = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        raise EngineError(f"Groq API request failed (HTTP {error.code}).") from error
    except (urllib.error.URLError, TimeoutError) as error:
        raise EngineError("Could not connect to the Groq API.") from error
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise EngineError("Groq API returned an invalid response.") from error

    try:
        answer = result["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as error:
        raise EngineError("Groq API response did not contain an assistant reply.") from error
    if not isinstance(answer, str) or not answer.strip():
        raise EngineError("Groq API returned an empty assistant reply.")
    return answer.strip()


def respond(db, message, user_id="local"):
    """Save a user message, answer a local command or request a model reply."""
    if not isinstance(message, str) or not message.strip():
        raise ValueError("message must be a non-empty string")
    if not isinstance(user_id, str) or not user_id:
        raise ValueError("user_id must be a non-empty string")
    message = message.strip()
    initialize_database(db)
    config = get_config()

    _save_message(db, "user", message, user_id)
    db.commit()

    actual_mode = "online" if config["mode"] == "online" and config["api_key"] else "offline"
    reply = _local_reply(db, message, config["model"], user_id, actual_mode)
    if reply is not None:
        _save_message(db, "assistant", reply, user_id)
        db.commit()
        return reply

    if config["mode"] != "online" or not config["api_key"]:
        from alpha_local_core import load_or_train
        local_model = load_or_train()
        reply = local_model.reply(message)
        _save_message(db, "assistant", reply, user_id)
        db.commit()
        return reply

    history = db.execute(
        "SELECT role, content FROM messages WHERE user_id = ? "
        "ORDER BY id DESC LIMIT 12",
        (user_id,),
    ).fetchall()
    history.reverse()
    notes = db.execute(
        "SELECT content FROM notes WHERE user_id = ? ORDER BY id DESC LIMIT 10",
        (user_id,),
    ).fetchall()
    note_context = "\n".join(f"- {row[0]}" for row in notes) or "(no saved notes)"
    messages = [
        {
            "role": "system",
            "content": f"{SYSTEM_PROMPT}\n\nSaved notes for context:\n{note_context}",
        },
        *({"role": role, "content": content} for role, content in history),
    ]
    reply = _request_completion(config["api_key"], config["model"], messages)
    _save_message(db, "assistant", reply, user_id)
    db.commit()
    return reply
