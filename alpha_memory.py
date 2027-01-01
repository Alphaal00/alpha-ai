"""ALPHA-owned memory: deterministic extraction, conflict-aware storage and recall.

No remote model, API, telemetry, or network dependency. Automatic learning is
intentionally conservative: only explicit, stable preference/project/goal/work
statements are extracted. Sensitive topics and credentials are excluded.
"""
import re
import sqlite3
from pathlib import Path

DEFAULT_DB = Path(__file__).with_name("alpha_memory.db")
TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)
SENSITIVE_RE = re.compile(
    r"(password|passwd|secret|\bapi.?key\b|\btoken\b|رمز عبور|گذرواژه|کلید خصوصی|"
    r"بیماری|دارو|تشخیص پزشکی|سلامت روان|مذهب|دین|گرایش جنسی|رابطه جنسی|"
    r"قومیت|نژاد|عضویت سیاسی|حزب سیاسی|سابقه کیفری)",
    re.IGNORECASE,
)
STOP_WORDS = {
    "من", "تو", "او", "ما", "شما", "آنها", "این", "آن", "یک", "و", "یا",
    "به", "از", "در", "با", "برای", "که", "را", "هستم", "است", "هست",
    "می", "کنم", "کردم", "دارم", "بود", "باشد", "the", "a", "an", "and",
    "or", "to", "of", "for", "i", "my", "me", "is", "am", "are", "this",
}

# category, key, value patterns; values must be explicit, not inferred.
PATTERNS = [
    ("preference", "language", r"(?:ترجیح می.?دهم|دوست دارم|می.?خواهم) پاسخ.?ها? به زبان (فارسی|انگلیسی|عربی|.*?)(?: باشد| باشند|$)"),
    ("preference", "response_style", r"(?:ترجیح می.?دهم|دوست دارم) پاسخ.?ها? (کوتاه|مفصل|دقیق|ساده|مرحله.?به.?مرحله)(?: باشد| باشند|$)"),
    ("goal", "goal", r"(?:هدفم|هدف من) (?:این است که |اینه که )?(.{4,180})"),
    ("project", "project", r"(?:پروژه.?ام|پروژه من) (?:به نام |اسمش )?(.{3,160})"),
    ("work", "occupation", r"(?:من )?(?:به عنوان|به.?عنوان) (.{2,100}) کار می.?کنم"),
    ("preference", "likes", r"(?:من )?(.{2,100}) را دوست دارم"),
    ("preference", "dislikes", r"(?:من )?از (.{2,100}) خوشم نمی.?آید"),
    ("preference", "response_style", r"(?:از این به بعد|همیشه) (.{4,160})"),
    ("goal", "goal", r"(?:my goal is|i want to) (.{4,180})"),
    ("project", "project", r"(?:my project is|i am building) (.{3,160})"),
    ("preference", "likes", r"i (?:really )?like (.{2,100})"),
]

def _clean(value):
    return re.sub(r"\s+", " ", value).strip(" \t\r\n.,،؛:!?؟")

def _tokens(text):
    return {
        token.casefold()
        for token in TOKEN_RE.findall(text.casefold())
        if len(token) > 1 and token not in STOP_WORDS
    }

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
                    confidence REAL NOT NULL DEFAULT 1.0,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """)
            columns = {row[1] for row in db.execute("PRAGMA table_info(alpha_memories)")}
            if "memory_key" not in columns:
                db.execute("ALTER TABLE alpha_memories ADD COLUMN memory_key TEXT")
            if "access_count" not in columns:
                db.execute(
                    "ALTER TABLE alpha_memories ADD COLUMN access_count INTEGER NOT NULL DEFAULT 0"
                )
            db.execute("""
                CREATE INDEX IF NOT EXISTS idx_alpha_memories_user_updated
                ON alpha_memories(user_id, updated_at DESC, id DESC)
            """)
            db.execute("""
                CREATE INDEX IF NOT EXISTS idx_alpha_memories_user_key
                ON alpha_memories(user_id, category, memory_key)
            """)

    def remember(self, content, user_id="local", category="general",
                 source="user", confidence=1.0, memory_key=None):
        if not isinstance(content, str) or not _clean(content):
            raise ValueError("memory content must be a non-empty string")
        if not isinstance(user_id, str) or not user_id:
            raise ValueError("user_id must be a non-empty string")
        if not isinstance(category, str) or not _clean(category):
            raise ValueError("category must be a non-empty string")
        if not isinstance(source, str) or not _clean(source):
            raise ValueError("source must be a non-empty string")
        confidence = float(confidence)
        if not 0.0 <= confidence <= 1.0:
            raise ValueError("confidence must be between 0 and 1")
        value = _clean(content)
        key = _clean(memory_key) if memory_key else None
        if SENSITIVE_RE.search(value):
            raise ValueError("sensitive content is not eligible for automatic memory")
        with self._connect() as db:
            existing = None
            if key:
                existing = db.execute(
                    """SELECT id FROM alpha_memories
                       WHERE user_id = ? AND category = ? AND memory_key = ?
                       ORDER BY id DESC LIMIT 1""",
                    (user_id, category.strip(), key),
                ).fetchone()
            if existing is None:
                existing = db.execute(
                    """SELECT id FROM alpha_memories
                       WHERE user_id = ? AND content = ? AND category = ?
                       ORDER BY id DESC LIMIT 1""",
                    (user_id, value, category.strip()),
                ).fetchone()
            if existing:
                db.execute(
                    """UPDATE alpha_memories
                       SET content = ?, source = ?, confidence = ?,
                           memory_key = COALESCE(?, memory_key),
                           updated_at = CURRENT_TIMESTAMP
                       WHERE id = ?""",
                    (value, source.strip(), confidence, key, existing[0]),
                )
                return existing[0]
            cursor = db.execute(
                """INSERT INTO alpha_memories
                   (user_id, content, category, source, confidence, memory_key)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (user_id, value, category.strip(), source.strip(), confidence, key),
            )
            return cursor.lastrowid

    def learn_from_message(self, message, user_id="local"):
        """Extract only explicit stable facts from an ordinary user message."""
        if not isinstance(message, str) or not message.strip():
            return []
        text = _clean(message)
        if SENSITIVE_RE.search(text):
            return []
        learned = []
        explicit = bool(re.search(
            r"(یادت باشه|به خاطر بسپار|یادبگیر|از این به بعد|"
            r"remember that|please remember|from now on)",
            text, re.IGNORECASE
        ))
        for category, key, pattern in PATTERNS:
            match = re.search(pattern, text, re.IGNORECASE)
            if not match:
                continue
            value = _clean(match.group(1))
            if len(value) < 3 or len(value) > 180 or SENSITIVE_RE.search(value):
                continue
            # Explicit preference/goal/project statements only; avoid capturing
            # arbitrary conversation fragments as permanent facts.
            if not explicit and category not in {"preference", "goal", "project", "work"}:
                continue
            memory_id = self.remember(
                value, user_id=user_id, category=category,
                source="auto_explicit" if explicit else "auto_pattern",
                confidence=0.88 if explicit else 0.78,
                memory_key=key,
            )
            learned.append(memory_id)
        return learned

    def recall(self, query="", user_id="local", limit=10):
        if not isinstance(user_id, str) or not user_id:
            raise ValueError("user_id must be a non-empty string")
        limit = max(1, min(int(limit), 100))
        with self._connect() as db:
            rows = db.execute(
                """SELECT id, content, category, source, confidence, updated_at,
                          COALESCE(access_count, 0)
                   FROM alpha_memories WHERE user_id = ?""",
                (user_id,),
            ).fetchall()
            if not query or not query.strip():
                rows.sort(key=lambda row: (row[5], row[0]), reverse=True)
                selected = rows[:limit]
            else:
                query_tokens = _tokens(query)
                scored = []
                category_aliases = {
                    "project": "پروژه", "preference": "ترجیح",
                    "goal": "هدف", "work": "کار",
                }
                for row in rows:
                    searchable = row[1] + " " + row[2] + " " + category_aliases.get(row[2], "")
                    content_tokens = _tokens(searchable)
                    overlap = len(query_tokens & content_tokens)
                    if not overlap:
                        continue
                    # Coverage is more robust than raw substring matching for
                    # Persian/English mixed text; exact token overlap wins.
                    score = overlap / max(1, len(query_tokens))
                    score += 0.15 * overlap / max(1, len(content_tokens))
                    score += min(float(row[4]), 1.0) * 0.02
                    scored.append((score, row))
                scored.sort(key=lambda pair: (pair[0], pair[1][5]), reverse=True)
                selected = [row for score, row in scored[:limit] if score >= 0.12]
            if selected:
                ids = [row[0] for row in selected]
                db.executemany(
                    """UPDATE alpha_memories
                       SET access_count = access_count + 1
                       WHERE id = ? AND user_id = ?""",
                    [(memory_id, user_id) for memory_id in ids],
                )
        return [
            {"id": row[0], "content": row[1], "category": row[2],
             "source": row[3], "confidence": row[4], "updated_at": row[5],
             "access_count": row[6] + 1}
            for row in selected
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
