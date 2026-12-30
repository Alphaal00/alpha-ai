"""Supabase-backed conversation and long-term memory; no local persistence."""
import json
import os
import urllib.error
import urllib.parse
import urllib.request


class CloudMemoryError(RuntimeError):
    """Cloud memory is not configured or unavailable."""


class CloudMemory:
    def __init__(self):
        self.base = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
        self.key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()
        if not self.base.startswith("https://") or not self.key:
            raise CloudMemoryError(
                "Cloud memory is not configured. Set SUPABASE_URL and "
                "SUPABASE_SERVICE_ROLE_KEY on the backend host."
            )

    def _request(self, method, table, query="", payload=None):
        url = self.base + "/rest/v1/" + table + (("?" + query) if query else "")
        data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            url, data=data, method=method,
            headers={
                "apikey": self.key, "Authorization": "Bearer " + self.key,
                "Content-Type": "application/json", "Accept": "application/json",
                "Prefer": "return=minimal",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                raw = response.read()
                return json.loads(raw.decode("utf-8")) if raw else []
        except urllib.error.HTTPError as error:
            detail = error.read(1024).decode("utf-8", "replace")
            raise CloudMemoryError("Supabase cloud memory rejected the request: " + detail) from error
        except (urllib.error.URLError, TimeoutError, ValueError) as error:
            raise CloudMemoryError("Supabase cloud memory request failed.") from error

    def append_message(self, user_id, role, content):
        self._request("POST", "alpha_chat_messages", payload={
            "user_id": user_id, "role": role, "content": content
        })

    def history(self, user_id, limit=12):
        query = urllib.parse.urlencode({
            "user_id": "eq." + user_id, "select": "role,content,created_at",
            "order": "created_at.desc", "limit": str(max(1, min(int(limit), 50))),
        })
        return list(reversed(self._request("GET", "alpha_chat_messages", query=query)))

    def recall(self, user_id, query_text, limit=8):
        query = urllib.parse.urlencode({
            "user_id": "eq." + user_id, "select": "id,content,category",
            "content": "ilike.*" + query_text[:80] + "*",
            "order": "updated_at.desc", "limit": str(max(1, min(int(limit), 20))),
        })
        return self._request("GET", "alpha_memories", query=query)

    def list_memories(self, user_id, query_text="", limit=50):
        filters = {
            "user_id": "eq." + user_id, "select": "id,content,category,created_at,updated_at",
            "order": "updated_at.desc", "limit": str(max(1, min(int(limit), 100))),
        }
        if query_text:
            filters["content"] = "ilike.*" + query_text[:80] + "*"
        return self._request("GET", "alpha_memories", query=urllib.parse.urlencode(filters))

    def remember(self, user_id, content, category="general"):
        if not isinstance(content, str) or not content.strip():
            raise ValueError("A non-empty memory content string is required.")
        rows = self._request("POST", "alpha_memories", payload={
            "user_id": user_id, "content": content.strip(),
            "category": str(category or "general")[:64],
        })
        return rows[0]["id"] if rows else None

    def forget_all(self, user_id):
        query = urllib.parse.urlencode({"user_id": "eq." + user_id})
        self._request("DELETE", "alpha_memories", query=query)
        return True

    def forget(self, user_id, memory_id):
        query = urllib.parse.urlencode({
            "user_id": "eq." + user_id, "id": "eq." + str(int(memory_id))
        })
        self._request("DELETE", "alpha_memories", query=query)
        return True
