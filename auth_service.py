"""Supabase Auth integration and per-account authentication policy."""

import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

import engine

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PASSWORD_RULES = (
    (re.compile(r"[a-z]"), "a lowercase letter"),
    (re.compile(r"[A-Z]"), "an uppercase letter"),
    (re.compile(r"\d"), "a number"),
    (re.compile(r"[^A-Za-z0-9]"), "a symbol"),
)
RATE_WINDOW_SECONDS = 15 * 60
RATE_IP_MAX = 20
RATE_ACCOUNT_MAX = 8
AUTH_PATH = "/auth/v1"


class _SameHostHTTPSRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, file_pointer, code, message, headers, new_url):
        current = urllib.parse.urlsplit(request.full_url)
        target = urllib.parse.urlsplit(new_url)
        try:
            same_origin = (
                target.scheme.lower() == "https"
                and target.hostname == current.hostname
                and target.port == current.port
            )
        except ValueError:
            same_origin = False
        if not same_origin:
            raise AuthError(502, "Authentication provider redirected insecurely.", "auth_provider_error")
        return super().redirect_request(
            request, file_pointer, code, message, headers, new_url
        )


class AuthError(RuntimeError):
    def __init__(self, status, message, code="auth_error"):
        super().__init__(message)
        self.status = status
        self.code = code


def _config():
    engine.load_dotenv()
    base_url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    api_key = (
        os.environ.get("SUPABASE_ANON_KEY", "").strip()
        or os.environ.get("SUPABASE_PUBLISHABLE_KEY", "").strip()
    )
    if not base_url or not api_key:
        raise AuthError(
            503,
            "Authentication is not configured. Set SUPABASE_URL and SUPABASE_ANON_KEY.",
            "auth_not_configured",
        )
    parsed = urllib.parse.urlsplit(base_url)
    if (
        parsed.scheme != "https"
        or not parsed.netloc
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
    ):
        raise AuthError(503, "SUPABASE_URL must be a valid HTTPS URL.", "auth_not_configured")
    return base_url + AUTH_PATH, api_key


def _redirect_path(path):
    redirect = os.environ.get("SUPABASE_AUTH_REDIRECT_URL", "").strip()
    if not redirect:
        return path
    parsed = urllib.parse.urlsplit(redirect)
    if parsed.scheme != "alphaai" or parsed.netloc != "auth-callback":
        raise AuthError(
            503,
            "SUPABASE_AUTH_REDIRECT_URL must use alphaai://auth-callback.",
            "auth_not_configured",
        )
    separator = "&" if "?" in path else "?"
    return path + separator + "redirect_to=" + urllib.parse.quote(redirect, safe="")


def normalize_email(email):
    if not isinstance(email, str):
        raise AuthError(400, "Enter a valid email address.", "invalid_email")
    email = email.strip().lower()
    if len(email) > 254 or not EMAIL_PATTERN.fullmatch(email):
        raise AuthError(400, "Enter a valid email address.", "invalid_email")
    return email


def _configured_owner_email():
    configured_email = os.environ.get("ALPHA_OWNER_EMAIL", "").strip()
    if not configured_email:
        return ""
    try:
        return normalize_email(configured_email)
    except AuthError as error:
        raise AuthError(
            503, "ALPHA_OWNER_EMAIL must be a valid email address.", "auth_not_configured"
        ) from error


def validate_password(password):
    if not isinstance(password, str) or len(password) < 12 or len(password) > 128:
        raise AuthError(
            400,
            "Password must be 12 to 128 characters and include a lowercase letter, "
            "an uppercase letter, a number, and a symbol.",
            "weak_password",
        )
    if any(not pattern.search(password) for pattern, _ in PASSWORD_RULES):
        raise AuthError(
            400,
            "Password must be 12 to 128 characters and include a lowercase letter, "
            "an uppercase letter, a number, and a symbol.",
            "weak_password",
        )


def initialize_auth_schema(db):
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS auth_rate_limits (
            fingerprint TEXT NOT NULL,
            action TEXT NOT NULL,
            window_start INTEGER NOT NULL,
            attempts INTEGER NOT NULL,
            PRIMARY KEY (fingerprint, action)
        )
        """
    )
    db.commit()


def _fingerprint(kind, action, value):
    return hashlib.sha256(f"{kind}:{action}:{value}".encode("utf-8")).hexdigest()


def check_rate_limit(db, action, email, client_ip):
    """Count an auth attempt against both its source address and email."""
    initialize_auth_schema(db)
    now = int(time.time())
    window_start = now - now % RATE_WINDOW_SECONDS
    email_key = _fingerprint("email", action, email)
    ip_key = _fingerprint("ip", action, client_ip or "unknown")
    buckets = ((ip_key, RATE_IP_MAX), (email_key, RATE_ACCOUNT_MAX))
    with db:
        for fingerprint, maximum in buckets:
            row = db.execute(
                "SELECT window_start, attempts FROM auth_rate_limits "
                "WHERE fingerprint = ? AND action = ?",
                (fingerprint, action),
            ).fetchone()
            attempts = row[1] if row and row[0] == window_start else 0
            if attempts >= maximum:
                return False
        for fingerprint, _ in buckets:
            db.execute(
                """
                INSERT INTO auth_rate_limits (fingerprint, action, window_start, attempts)
                VALUES (?, ?, ?, 1)
                ON CONFLICT(fingerprint, action) DO UPDATE SET
                    attempts = CASE
                        WHEN auth_rate_limits.window_start = excluded.window_start
                        THEN auth_rate_limits.attempts + 1
                        ELSE 1
                    END,
                    window_start = excluded.window_start
                """,
                (fingerprint, action, window_start),
            )
    return True


def _provider_request(path, payload=None, access_token=None, method=None):
    auth_url, api_key = _config()
    body = None
    if payload is not None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = {"apikey": api_key, "Accept": "application/json"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    if access_token:
        headers["Authorization"] = f"Bearer {access_token}"
    request = urllib.request.Request(
        auth_url + path,
        data=body,
        headers=headers,
        method=method or ("POST" if body is not None else "GET"),
    )
    try:
        opener = urllib.request.build_opener(_SameHostHTTPSRedirectHandler())
        with opener.open(request, timeout=15) as response:
            raw = response.read()
            return json.loads(raw.decode("utf-8")) if raw else {}
    except urllib.error.HTTPError as error:
        try:
            provider_error = json.loads(error.read().decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            provider_error = {}
        if not isinstance(provider_error, dict):
            provider_error = {}
        error_code = str(provider_error.get("error_code", "")).lower()
        error_message = str(
            provider_error.get("msg", provider_error.get("message", ""))
        ).lower()
        if error_code in ("email_not_confirmed", "email_not_verified") or (
            "email not confirmed" in error_message
        ):
            raise AuthError(
                403, "Verify your email before signing in.", "email_not_verified"
            ) from error
        if error.code in (401, 403):
            raise AuthError(401, "The session or credentials are invalid.", "unauthorized") from error
        if error.code == 429:
            raise AuthError(429, "Too many authentication requests. Try again later.", "rate_limited") from error
        if error.code in (400, 422):
            if path.startswith("/token?grant_type=password"):
                raise AuthError(
                    401, "Email or password is incorrect.", "unauthorized"
                ) from error
            raise AuthError(400, "The authentication request could not be completed.", "auth_rejected") from error
        raise AuthError(502, "The authentication provider is temporarily unavailable.", "auth_provider_error") from error
    except (urllib.error.URLError, TimeoutError) as error:
        raise AuthError(503, "Could not reach the authentication provider.", "auth_provider_unavailable") from error
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise AuthError(502, "The authentication provider returned an invalid response.", "auth_provider_error") from error


def _session_response(result):
    user = result.get("user")
    if user is None and isinstance(result.get("id"), str):
        user = result
    if not isinstance(user, dict):
        raise AuthError(502, "The authentication provider returned an invalid session.", "auth_provider_error")
    access_token = result.get("access_token")
    refresh_token = result.get("refresh_token")
    if not isinstance(access_token, str) or not isinstance(refresh_token, str):
        return {"user": _safe_user(user), "session": None}
    return {
        "user": _safe_user(user),
        "session": {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "expires_in": result.get("expires_in", 3600),
            "token_type": result.get("token_type", "bearer"),
        },
    }


def _safe_user(user):
    metadata = user.get("user_metadata")
    if not isinstance(metadata, dict):
        metadata = {}
    email = user.get("email")
    email_confirmed = bool(user.get("email_confirmed_at") or user.get("confirmed_at"))
    owner_email = _configured_owner_email()
    return {
        "id": user.get("id"),
        "email": email,
        "email_confirmed": email_confirmed,
        "display_name": metadata.get("display_name", ""),
        "is_owner": (
            email_confirmed
            and isinstance(email, str)
            and bool(owner_email)
            and email.strip().lower() == owner_email
        ),
    }


def register(db, email, password, client_ip):
    email = normalize_email(email)
    validate_password(password)
    if not check_rate_limit(db, "register", email, client_ip):
        raise AuthError(429, "Too many attempts. Try again later.", "rate_limited")
    result = _provider_request(
        _redirect_path("/signup"),
        {"email": email, "password": password},
    )
    return _session_response(result)


def login(db, email, password, client_ip):
    email = normalize_email(email)
    if not isinstance(password, str) or not password:
        raise AuthError(400, "Enter your password.", "invalid_password")
    if not check_rate_limit(db, "login", email, client_ip):
        raise AuthError(429, "Too many attempts. Try again later.", "rate_limited")
    result = _provider_request(
        "/token?grant_type=password",
        {"email": email, "password": password},
    )
    return _session_response(result)


def refresh(refresh_token):
    if not isinstance(refresh_token, str) or not refresh_token.strip():
        raise AuthError(400, "A refresh token is required.", "invalid_refresh_token")
    result = _provider_request(
        "/token?grant_type=refresh_token",
        {"refresh_token": refresh_token},
    )
    return _session_response(result)


def logout(access_token):
    _provider_request("/logout?scope=local", access_token=access_token, method="POST")
    return {"logged_out": True}


def forgot_password(db, email, client_ip):
    email = normalize_email(email)
    if not check_rate_limit(db, "recover", email, client_ip):
        raise AuthError(429, "Too many attempts. Try again later.", "rate_limited")
    _provider_request(_redirect_path("/recover"), {"email": email})
    return {"message": "If the account exists, password recovery instructions have been sent."}


def resend_verification(db, email, client_ip):
    email = normalize_email(email)
    if not check_rate_limit(db, "resend", email, client_ip):
        raise AuthError(429, "Too many attempts. Try again later.", "rate_limited")
    _provider_request(
        _redirect_path("/resend"), {"type": "signup", "email": email}
    )
    return {"message": "If verification is still needed, a new email has been sent."}


def verify_email(db, token_hash, verification_type, client_ip):
    if not isinstance(token_hash, str) or not token_hash.strip() or len(token_hash) > 4096:
        raise AuthError(400, "Verification link is invalid or expired.", "invalid_verification")
    if verification_type not in ("signup", "email", "recovery", "invite", "magiclink"):
        raise AuthError(400, "Verification link is invalid or expired.", "invalid_verification")
    fingerprint = hashlib.sha256(token_hash.encode("utf-8")).hexdigest()
    if not check_rate_limit(db, "verify", fingerprint, client_ip):
        raise AuthError(429, "Too many attempts. Try again later.", "rate_limited")
    result = _provider_request(
        "/verify",
        {"token_hash": token_hash, "type": verification_type},
    )
    return _session_response(result)


def authenticate(access_token):
    if not isinstance(access_token, str) or not access_token.strip():
        raise AuthError(401, "Sign in to continue.", "unauthorized")
    result = _provider_request("/user", access_token=access_token)
    user = _safe_user(result)
    if not isinstance(user["id"], str) or not user["id"]:
        raise AuthError(401, "The session is invalid.", "unauthorized")
    if not user["email_confirmed"]:
        raise AuthError(403, "Verify your email before continuing.", "email_not_verified")
    return user


def update_profile(access_token, display_name):
    if not isinstance(display_name, str):
        raise AuthError(400, "Enter a display name.", "invalid_profile")
    display_name = display_name.strip()
    if not display_name or len(display_name) > 80:
        raise AuthError(400, "Display name must be 1 to 80 characters.", "invalid_profile")
    result = _provider_request(
        "/user",
        {"data": {"display_name": display_name}},
        access_token=access_token,
        method="PUT",
    )
    return _safe_user(result)


def update_password(access_token, password):
    validate_password(password)
    _provider_request(
        "/user",
        {"password": password},
        access_token=access_token,
        method="PUT",
    )
    return {"password_updated": True}


def google_authorize_url(challenge):
    if not isinstance(challenge, str) or not re.fullmatch(r"[A-Za-z0-9_-]{43,128}", challenge):
        raise AuthError(400, "Invalid PKCE challenge.", "invalid_oauth")
    auth_url, _ = _config()
    redirect = os.environ.get("ALPHA_WEB_AUTH_REDIRECT_URL", "").strip()
    parsed = urllib.parse.urlsplit(redirect)
    if parsed.scheme != "https" or not parsed.hostname or parsed.query or parsed.fragment:
        raise AuthError(503, "Configure the HTTPS web OAuth callback.", "auth_not_configured")
    params = urllib.parse.urlencode({"provider": "google", "redirect_to": redirect, "code_challenge": challenge, "code_challenge_method": "s256"})
    return {"url": auth_url + "/authorize?" + params}


def google_exchange(code, verifier):
    if not isinstance(code, str) or not code or len(code) > 4096 or not isinstance(verifier, str) or not re.fullmatch(r"[A-Za-z0-9._~-]{43,128}", verifier):
        raise AuthError(400, "Invalid OAuth callback.", "invalid_oauth")
    return _session_response(_provider_request("/token?grant_type=pkce", {"auth_code": code, "code_verifier": verifier}))
