"""Independent optional internet layer for ALPHA CORE.

The local engine remains authoritative. This module is called only when the
user explicitly requests a web search. It sends the search query alone to the
public search provider; it never sends chat history, SQLite memory, credentials,
or calls a remote AI model.
"""
from web_search import search_web as _search_web

LAYER_NAME = "ALPHA ONLINE LAYER"
LAYER_VERSION = "1.0"
MAX_QUERY_CHARS = 200


class OnlineLayerError(RuntimeError):
    """A network-layer failure that must not disable the local core."""


def status():
    """Static capability status; does not perform a network request."""
    return {
        "name": LAYER_NAME,
        "version": LAYER_VERSION,
        "enabled": True,
        "mode": "explicit_public_web_search",
        "requires_internet": True,
        "external_ai_model": False,
        "shares_chat_history": False,
        "shares_local_memory": False,
    }


def search_web(query):
    """Search the public web on explicit request, without involving an AI API."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("متن جست‌وجو خالی است.")
    query = " ".join(query.split())
    if len(query) > MAX_QUERY_CHARS:
        query = query[:MAX_QUERY_CHARS]
    try:
        return _search_web(query)
    except (RuntimeError, OSError, ValueError) as error:
        raise OnlineLayerError(
            "اتصال آنلاین در دسترس نیست؛ هسته آفلاین همچنان فعال می‌ماند."
        ) from error
