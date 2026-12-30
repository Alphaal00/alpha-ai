"""RLS-enforced Supabase storage for ALPHA encrypted records.

Uses the caller's verified Supabase access token, never a service-role key.
The database RLS policy remains the final tenant boundary.
"""
import json
import os
import urllib.error
import urllib.parse
import urllib.request



class SecureStoreError(RuntimeError):
    pass


def _config():
    base = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    api_key = (os.environ.get("SUPABASE_ANON_KEY", "").strip()
               or os.environ.get("SUPABASE_PUBLISHABLE_KEY", "").strip())
    if not base.startswith("https://") or not api_key:
        raise SecureStoreError("Secure ALPHA storage is not configured.")
    return base + "/rest/v1/alpha_secure_records", api_key


def _request(method, token, query="", payload=None):
    endpoint, api_key = _config()
    url = endpoint + (("?" + query) if query else "")
    headers = {
        "apikey": api_key,
        "Authorization": "Bearer " + token,
        "Accept": "application/json",
    }
    data = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        headers["Prefer"] = "return=representation"
        data = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            raw = response.read()
            return json.loads(raw.decode("utf-8")) if raw else []
    except urllib.error.HTTPError as exc:
        # Never pass provider response bodies or tokens into application logs.
        if exc.code in (401, 403):
            raise SecureStoreError("Secure storage authorization was rejected.") from exc
        raise SecureStoreError("Secure storage request failed.") from exc
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise SecureStoreError("Secure storage is temporarily unavailable.") from exc


def save_memory(user_id, access_token, content, category="general"):
    if not isinstance(content, str) or not content.strip():
        raise ValueError("Memory content must be a non-empty string.")
    try:
        from alpha_crypto import encrypt_text, AlphaCryptoError
        ciphertext, nonce, version = encrypt_text(
            content.strip(), user_id=user_id, record_type="memory"
        )
    except (ImportError, AlphaCryptoError) as exc:
        raise SecureStoreError("Encrypted memory is not configured on this server.") from exc
    row = {
        "user_id": user_id,
        "record_type": "memory",
        "ciphertext": "\\x" + ciphertext.hex(),
        "nonce": "\\x" + nonce.hex(),
        "key_version": version,
        "metadata": {"category": str(category)[:80]},
    }
    result = _request("POST", access_token, payload=row)
    if not result:
        raise SecureStoreError("Secure memory write was not confirmed.")
    return result[0]["id"]


def list_memories(user_id, access_token, limit=50):
    limit = max(1, min(int(limit), 100))
    query = urllib.parse.urlencode({
        "select": "id,ciphertext,nonce,key_version,metadata,created_at",
        "record_type": "eq.memory",
        "user_id": "eq." + user_id,
        "order": "created_at.desc",
        "limit": str(limit),
    })
    rows = _request("GET", access_token, query=query)
    try:
        from alpha_crypto import decrypt_text, AlphaCryptoError
    except ImportError as exc:
        raise SecureStoreError("Encrypted memory support is unavailable on this server.") from exc
    result = []
    for row in rows:
        try:
            ciphertext = bytes.fromhex(row["ciphertext"].removeprefix("\\x"))
            nonce = bytes.fromhex(row["nonce"].removeprefix("\\x"))
            content = decrypt_text(
                ciphertext, nonce, int(row["key_version"]),
                user_id=user_id, record_type="memory"
            )
        except (KeyError, TypeError, ValueError, AlphaCryptoError) as exc:
            raise SecureStoreError("A secure memory record could not be authenticated.") from exc
        result.append({
            "id": row["id"],
            "content": content,
            "category": (row.get("metadata") or {}).get("category", "general"),
            "created_at": row.get("created_at"),
        })
    return result


def delete_memory(memory_id, user_id, access_token):
    if not isinstance(memory_id, str) or not memory_id:
        raise ValueError("A memory record id is required.")
    query = urllib.parse.urlencode({
        "id": "eq." + memory_id,
        "record_type": "eq.memory",
        "user_id": "eq." + user_id,
        "select": "id",
    })
    rows = _request("DELETE", access_token, query=query)
    return bool(rows)

def delete_all_memories(user_id, access_token):
    query = urllib.parse.urlencode({
        "record_type": "eq.memory",
        "user_id": "eq." + user_id,
        "select": "id",
    })
    rows = _request("DELETE", access_token, query=query)
    return len(rows)
