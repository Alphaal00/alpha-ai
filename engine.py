"""Offline-first deterministic core and SQLite memory for ALPHA AI 6.0.

This module deliberately has no remote-model, API-key, network, or third-party
runtime dependency. It is an initial symbolic core, not a trained neural LM.
"""
import sqlite3
from pathlib import Path

from alpha_memory import AlphaMemory

ENGINE_NAME = "ALPHA AI 6.0"
CORE_NAME = "ALPHA CORE 6.0 OFFLINE"
CORE_MODE = "OFFLINE_SYMBOLIC"
DATABASE_PATH = Path(__file__).with_name("alpha_memory.db")


class EngineError(RuntimeError):
    """An actionable local engine error."""


def get_config():
    """Return local runtime configuration; retained for server compatibility."""
    return {"mode": CORE_MODE, "model": "ALPHA-LOCAL-RULE-CORE"}


def connect_db(path=None):
    db = sqlite3.connect(path or DATABASE_PATH, timeout=10)
    db.execute("PRAGMA busy_timeout = 10000")
    return db


def initialize_database(db):
    db.executescript("""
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
    """)
    for table in ("messages", "notes"):
        columns = {row[1] for row in db.execute(f"PRAGMA table_info({table})")}
        if "user_id" not in columns:
            db.execute(f"ALTER TABLE {table} ADD COLUMN user_id TEXT NOT NULL DEFAULT ''")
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


def _status(db, user_id):
    total = db.execute(
        "SELECT COUNT(*) FROM messages WHERE user_id = ?", (user_id,)
    ).fetchone()[0]
    return (
        f"{CORE_NAME}: ONLINE\n"
        "NETWORK MODEL: NOT USED\n"
        "SQLITE MEMORY: ACTIVE\n"
        f"TOTAL MESSAGES: {total}"
    )


def _normalize(text):
    text = text.strip().lower()
    punctuation = "؟?!.,،؛:"
    end = len(text)
    while end > 0 and text[end - 1] in punctuation:
        end -= 1
    return text[:end].strip()


def _local_reply(db, message, user_id):
    clean = _normalize(message)

    if clean in {"وضعیت", "status", "/status"}:
        return _status(db, user_id)

    if clean.startswith(("یادآوری ", "یادت هست ", "یادت میاد ", "recall ")):
        prefix = next(
            item for item in ("یادآوری ", "یادت هست ", "یادت میاد ", "recall ")
            if clean.startswith(item)
        )
        query = message.strip()[len(prefix):].strip()
        memories = AlphaMemory(DATABASE_PATH).recall(
            query=query, user_id=user_id, limit=8
        )
        if not memories:
            return "در حافظه اختصاصی ALPHA مورد مرتبطی پیدا نکردم."
        return "موارد مرتبطی که ALPHA به یاد آورد:\n" + "\n".join(
            "[{}] {} (شناسه: {})".format(item["category"], item["content"], item["id"])
            for item in memories
        )

    if clean in {"حافظه", "memory", "/memory"}:
        memories = AlphaMemory(DATABASE_PATH).recall(user_id=user_id, limit=10)
        notes = db.execute(
            "SELECT content FROM notes WHERE user_id = ? ORDER BY id DESC LIMIT 10",
            (user_id,),
        ).fetchall()
        if not memories and not notes:
            return "حافظه اختصاصی ALPHA هنوز اطلاعاتی برای این کاربر ندارد."
        lines = ["حافظه اختصاصی ALPHA:"]
        lines.extend(
            "{}. [{}] {}".format(i, item["category"], item["content"])
            for i, item in enumerate(memories, 1)
        )
        if notes:
            lines.append("یادداشت‌های قدیمی:")
            lines.extend("{}. {}".format(i, row[0]) for i, row in enumerate(notes, 1))
        return "\n".join(lines)

    for prefix in ("یادبگیر ", "به خاطر بسپار ", "remember "):
        if clean.startswith(prefix):
            value = message.strip()[len(prefix):].strip()
            if not value:
                return "متن حافظه خالی است."
            try:
                AlphaMemory(DATABASE_PATH).remember(value, user_id=user_id)
            except ValueError:
                return "این متن شامل اطلاعات حساس یا نامعتبر است و در حافظه ذخیره نشد."
            return "این اطلاعات در حافظه اختصاصی ALPHA ذخیره شد."

    if clean.startswith("فراموش کن ") and clean != "فراموش کن همه":
        memory_id = clean[len("فراموش کن "):].strip()
        if not memory_id.isdigit():
            return "برای حذف یک مورد، شناسه عددی آن را بنویس؛ یا از «فراموش کن همه» استفاده کن."
        removed = AlphaMemory(DATABASE_PATH).forget(int(memory_id), user_id=user_id)
        return "مورد حافظه حذف شد." if removed else "این مورد در حافظه این کاربر پیدا نشد."

    if clean in {"فراموش کن همه", "پاک کردن حافظه", "/memory/clear"}:
        removed = AlphaMemory(DATABASE_PATH).forget_all(user_id=user_id)
        db.execute("DELETE FROM notes WHERE user_id = ?", (user_id,))
        db.commit()
        return "{} مورد از حافظه اختصاصی و یادداشت‌های قدیمی پاک شد.".format(removed)

    for prefix in ("یادداشت ", "note "):
        if clean.startswith(prefix):
            note = message.strip()[len(prefix):].strip()
            if not note:
                return "متن یادداشت خالی است."
            db.execute(
                "INSERT INTO notes (content, user_id) VALUES (?, ?)", (note, user_id)
            )
            return "یادداشت در حافظه SQLite محلی ذخیره شد."

    if clean in {"سلام", "سلام alpha", "درود", "hello", "hi", "hey"}:
        return "سلام! من ALPHA CORE هستم و در این حالت بدون اتصال به مدل ابری کار می‌کنم. چطور می‌توانم کمک کنم؟"
    if clean in {"خوبی", "حالت چطوره", "چطوری"}:
        return "ممنون، هسته محلی فعال است و حافظه SQLite در دسترس است."
    if clean in {"ممنون", "مرسی", "سپاس", "thanks", "thank you"}:
        return "خواهش می‌کنم."
    if clean in {"کمک", "راهنما", "help"}:
        return (
            "فرمان‌های آفلاین موجود:\n"
            "• یادداشت <متن> — ذخیره در حافظه محلی\n"
            "• حافظه — نمایش حافظه اختصاصی\n"
            "• یادآوری <موضوع> — بازیابی مورد مرتبط\n"
            "• یادبگیر <متن> — ذخیره صریح اطلاعات\n"
            "• وضعیت — نمایش وضعیت هسته"
        )
    if any(term in clean for term in ("تو کی هستی", "اسمت چیه", "who are you")):
        return "من ALPHA AI هستم؛ هسته فعلی من مستقل و آفلاین است و پاسخ‌ها را با قواعد محلی تولید می‌کند."
    search_prefixes = ("جستجو:", "جستجو ", "وبگردی:", "وبگردی ", "/search ")
    for prefix in search_prefixes:
        if clean.startswith(prefix):
            query = message[len(prefix):].strip()
            if not query:
                return "برای جست‌وجو، عبارت را بعد از «جستجو:» بنویس."
            try:
                from online_layer import search_web
                return search_web(query)
            except (ImportError, RuntimeError, ValueError) as error:
                return f"جست‌وجوی اینترنت انجام نشد: {error}"

    if any(term in clean for term in ("اینترنت", "وب", "جستجو", "search", "internet")):
        return "اتصال اینترنت برای جست‌وجوی زنده آماده است. برای استفاده بنویس: جستجو: موضوع موردنظر. هسته عصبی و حافظه همچنان محلی و مستقل می‌مانند."
    # Small from-scratch neural intent classifier for familiar variants.
    try:
        from neural_core import predict
        intent, confidence = predict(message)
        if confidence >= 0.78:
            neural_replies = {
                "greeting": "سلام! من ALPHA CORE هستم؛ هسته محلی و مستقل.",
                "thanks": "خواهش می‌کنم.",
                "identity": "من ALPHA AI هستم؛ هسته فعلی آفلاین است و از شبکه عصبی کوچک آموزش‌دیده برای تشخیص چند نیت پایه استفاده می‌کند.",
                "help": "فرمان‌های آفلاین: یادداشت <متن>، حافظه، وضعیت و کمک.",
                "wellbeing": "ممنون؛ هسته محلی فعال است و حافظه SQLite در دسترس است.",
            }
            if intent in neural_replies:
                return neural_replies[intent]
    except (ImportError, OSError, ValueError, KeyError):
        pass

    return (
        "پیامت را در حافظه گفتگو ثبت کردم، اما هسته آفلاین فعلی هنوز دانش یا قاعده "
        "کافی برای پاسخ دقیق به این موضوع ندارد. این محدودیت واقعی نسخه پایه است؛ "
        "برای پاسخ‌گویی گسترده‌تر باید هسته عصبی اختصاصی با داده‌های مجاز آموزش داده و ارزیابی شود."
    )


def respond(db, message, user_id="local"):
    """Save and answer using only local rules and SQLite."""
    if not isinstance(message, str) or not message.strip():
        raise ValueError("message must be a non-empty string")
    if not isinstance(user_id, str) or not user_id:
        raise ValueError("user_id must be a non-empty string")
    message = message.strip()
    initialize_database(db)
    _save_message(db, "user", message, user_id)
    db.commit()
    # Learn only conservative, explicit stable facts; never send data outside ALPHA.
    AlphaMemory(DATABASE_PATH).learn_from_message(message, user_id=user_id)
    reply = _local_reply(db, message, user_id)
    _save_message(db, "assistant", reply, user_id)
    db.commit()
    return reply
