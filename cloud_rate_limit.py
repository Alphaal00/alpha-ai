"""Atomic Supabase-backed authentication rate limiting."""
import json
import os
import urllib.error
import urllib.request


class CloudRateLimitError(RuntimeError):
    """Cloud rate limiting is unavailable."""


class CloudRateLimiter:
    def __init__(self):
        self.base = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
        self.key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()
        if not self.base.startswith("https://") or not self.key:
            raise CloudRateLimitError("Cloud rate limiting is not configured.")

    def check(self, fingerprint, action, window_start, maximum):
        url = self.base + "/rest/v1/rpc/alpha_check_auth_rate_limit"
        payload = json.dumps({
            "p_fingerprint": fingerprint,
            "p_action": action,
            "p_window_start": int(window_start),
            "p_max_attempts": int(maximum),
        }).encode("utf-8")
        request = urllib.request.Request(
            url, data=payload, method="POST",
            headers={
                "apikey": self.key,
                "Authorization": "Bearer " + self.key,
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=15) as response:
                return json.loads(response.read().decode("utf-8")) is True
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError) as error:
            raise CloudRateLimitError("Supabase cloud rate limiter request failed.") from error
