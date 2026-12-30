"""Online-only ALPHA engine backed by ALPHA-native model weights."""
import sqlite3
from pathlib import Path
from alpha_memory import AlphaMemory
from alpha_lm.online_runtime import ModelUnavailable, generate, model_status

ENGINE_NAME = "ALPHA AI"
CORE_NAME = "ALPHA-LM ONLINE"
CORE_MODE = "ONLINE_NATIVE_MODEL"
DATABASE_PATH = Path(__file__).with_name("alpha_memory.db")


class EngineError(RuntimeError):
    """The proprietary ALPHA model is unavailable or failed."""


def get_config():
    status = model_status()
    return {"mode": CORE_MODE, "model": "ALPHA-LM",
            "model_ready": status["ready"], "checkpoint": status["checkpoint"],
            "device": status["device"], "reason": status.get("reason")}


def connect_db(path=None):
    db = sqlite3.connect(path or DATABASE_PATH, timeout=10)
    db.execute("PRAGMA busy_timeout = 10000")
    return db


def initialize_database(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
            content TEXT NOT NULL, user_id TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            content TEXT NOT NULL, user_id TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
    """)
    for table in ("messages", "notes"):
        columns = {row[1] for row in db.execute(f"PRAGMA table_info({table})")}
        if "user_id" not in columns:
            db.execute(f"ALTER TABLE {table} ADD COLUMN user_id TEXT NOT NULL DEFAULT ''")
        db.execute(f"CREATE INDEX IF NOT EXISTS idx_{table}_user_id_id ON {table} (user_id, id)")
    db.commit()


def _save_message(db, role, content, user_id):
    db.execute("INSERT INTO messages (role, content, user_id) VALUES (?, ?, ?)",
               (role, content, user_id))


def _build_prompt(db, message, user_id):
    history = db.execute(
        "SELECT role, content FROM messages WHERE user_id = ? ORDER BY id DESC LIMIT 12",
        (user_id,),
    ).fetchall()
    history.reverse()
    memories = AlphaMemory(DATABASE_PATH).recall(query=message, user_id=user_id, limit=8)
    memory_text = "\n".join(
        f"- [{item['category']}] {item['content']}" for item in memories
    ) or "No relevant saved memories."
    turns = "\n".join(
        ("کاربر" if role == "user" else "ALPHA") + ": " + content
        for role, content in history
    )
    return (
        "تو ALPHA AI هستی؛ هوش مصنوعی مستقل با مدل زبانی اختصاصی ALPHA-LM. "
        "به فارسی روشن، دقیق و آموزشی پاسخ بده. معلم‌محور باش: مفهوم را مرحله‌ای "
        "توضیح بده، سطح یادگیرنده را از گفتگو تخمین بزن، مثال و تمرین بده و "
        "بازخورد اصلاحی ارائه کن. حافظه را فقط زمینه بدان و چیزی را جعل نکن. "
        "اگر پاسخ را نمی‌دانی، شفاف بگو.\n\nحافظه مرتبط:\n" + memory_text +
        "\n\nتاریخچه:\n" + turns + "\n\nپاسخ ALPHA:"
    )


def respond(db, message, user_id="local"):
    """Save a turn and generate only with the hosted ALPHA-LM model."""
    if not isinstance(message, str) or not message.strip():
        raise ValueError("message must be a non-empty string")
    if not isinstance(user_id, str) or not user_id:
        raise ValueError("user_id must be a non-empty string")
    message = message.strip()
    initialize_database(db)
    _save_message(db, "user", message, user_id)
    db.commit()
    AlphaMemory(DATABASE_PATH).learn_from_message(message, user_id=user_id)
    try:
        reply = generate(_build_prompt(db, message, user_id))
    except ModelUnavailable as error:
        raise EngineError(str(error)) from error
    if not isinstance(reply, str) or not reply.strip():
        raise EngineError("ALPHA-LM returned an empty response.")
    reply = reply.strip()
    _save_message(db, "assistant", reply, user_id)
    db.commit()
    return reply
