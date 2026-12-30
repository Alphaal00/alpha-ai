"""ALPHA CORE private persistent memory (SQLite, standard library only).

This module stores user-owned memories locally. It does not call remote models,
memory services, telemetry, or network APIs.
"""
import sqlite3
from pathlib import Path

DEFAULT_DB = Path(__file__).with_name("alpha_memory.db")


class AlphaMemory:
    def __init__(self, db_path=None):
        self.db_path = str(db_path or DEFAULT_DB)
        self._initialize()

    def _connect(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.execute("PRAGMA busy_timeout = 10000")
        return db

    def _initialize(self):
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS alpha_memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    content TEXT NOT NULL,
                    category TEXT NOT NULL DEFAULT 'general',
                    source TEXT NOT NULL DEFAULT 'user',
                    confidence REAL NOT NULL DEFAULT 1.0
                        CHECK (confidence >= 0.0 AND confidence <= 1.0),
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """)
            db.execute("""
                CREATE INDEX IF NOT EXISTS idx_alpha_memories_user_updated
                ON alpha_memories(user_id, updated_at DESC, id DESC)
            """)

    def remember(self, content, user_id="local", category="general",
                 source="user", confidence=1.0):
        if not isinstance(content, str) or not content.strip():
            raise ValueError("memory content must be a non-empty string")
        if not isinstance(user_id, str) or not user_id:
            raise ValueError("user_id must be a non-empty string")
        if not isinstance(category, str) or not category.strip():
            raise ValueError("category must be a non-empty string")
        if not isinstance(source, str) or not source.strip():
            raise ValueError("source must be a non-empty string")
        confidence = float(confidence)
        if not 0.0 <= confidence <= 1.0:
            raise ValueError("confidence must be between 0 and 1")
        value = content.strip()
        with self._connect() as db:
            existing = db.execute(
                """SELECT id FROM alpha_memories
                   WHERE user_id = ? AND content = ? AND category = ?
                   ORDER BY id DESC LIMIT 1""",
                (user_id, value, category.strip()),
            ).fetchone()
            if existing:
                db.execute(
                    """UPDATE alpha_memories
                       SET source = ?, confidence = ?, updated_at = CURRENT_TIMESTAMP
                       WHERE id = ?""",
                    (source.strip(), confidence, existing[0]),
                )
                return existing[0]
            cursor = db.execute(
                """INSERT INTO alpha_memories
                   (user_id, content, category, source, confidence)
                   VALUES (?, ?, ?, ?, ?)""",
                (user_id, value, category.strip(), source.strip(), confidence),
            )
            return cursor.lastrowid

    def recall(self, query="", user_id="local", limit=10):
        if not isinstance(user_id, str) or not user_id:
            raise ValueError("user_id must be a non-empty string")
        limit = max(1, min(int(limit), 100))
        with self._connect() as db:
            if query and query.strip():
                terms = [term for term in query.strip().split() if term]
                clauses = " AND ".join("content LIKE ?" for _ in terms)
                params = [user_id] + ["%" + term + "%" for term in terms] + [limit]
                rows = db.execute(
                    f"""SELECT id, content, category, source, confidence, updated_at
                        FROM alpha_memories WHERE user_id = ? AND {clauses}
                        ORDER BY updated_at DESC, id DESC LIMIT ?""",
                    params,
                ).fetchall()
            else:
                rows = db.execute(
                    """SELECT id, content, category, source, confidence, updated_at
                       FROM alpha_memories WHERE user_id = ?
                       ORDER BY updated_at DESC, id DESC LIMIT ?""",
                    (user_id, limit),
                ).fetchall()
        return [
            {"id": row[0], "content": row[1], "category": row[2],
             "source": row[3], "confidence": row[4], "updated_at": row[5]}
            for row in rows
        ]

    def forget(self, memory_id, user_id="local"):
        with self._connect() as db:
            cursor = db.execute(
                "DELETE FROM alpha_memories WHERE id = ? AND user_id = ?",
                (int(memory_id), user_id),
            )
            return cursor.rowcount == 1

    def forget_all(self, user_id="local"):
        with self._connect() as db:
            cursor = db.execute(
                "DELETE FROM alpha_memories WHERE user_id = ?", (user_id,)
            )
            return cursor.rowcount

    def count(self, user_id="local"):
        with self._connect() as db:
            return db.execute(
                "SELECT COUNT(*) FROM alpha_memories WHERE user_id = ?",
                (user_id,),
            ).fetchone()[0]
