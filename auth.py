"""SQLite-backed authentication for ALPHA AI 6.0."""

import hashlib
import os
import re
import secrets
import smtplib
import sqlite3
import ssl
import time
import uuid
from email.message import EmailMessage

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, VerifyMismatchError

ACCESS_SECONDS = 15 * 60
SESSION_SECONDS = 30 * 24 * 60 * 60
VERIFY_SECONDS = 24 * 60 * 60
RESET_SECONDS = 60 * 60
PASSWORD_HASHER = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=1)
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class AuthError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


class EmailDeliveryError(Exception):
    pass


def normalize_email(email):
    if not isinstance(email, str):
        raise AuthError(400, "A valid email address is required.")
    email = email.strip().lower()
    if len(email) > 254 or not EMAIL_PATTERN.fullmatch(email):
        raise AuthError(400, "A valid email address is required.")
    return email


def validate_password(password):
    if not isinstance(password, str) or len(password) < 12 or len(password) > 128:
        raise AuthError(400, "Password must be 12 to 128 characters.")
    if (not any(c.islower() for c in password)
            or not any(c.isupper() for c in password)
            or not any(c.isdigit() for c in password)
            or not any(not c.isalnum() for c in password)):
        raise AuthError(
            400, "Password must include lowercase, uppercase, numeric, and symbol characters."
        )


def _token_hash(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _new_token():
    return secrets.token_urlsafe(32)


def _store_token(db, token, user_id, kind, expires_at, session_id=None):
    db.execute(
        """INSERT INTO auth_tokens
           (token_hash, user_id, session_id, token_type, expires_at)
           VALUES (?, ?, ?, ?, ?)""",
        (_token_hash(token), user_id, session_id, kind, expires_at),
    )


def _email_config():
    settings = {
        "host": os.environ.get("SMTP_HOST", "").strip(),
        "user": os.environ.get("SMTP_USER", "").strip(),
        "password": os.environ.get("SMTP_PASSWORD", ""),
        "sender": os.environ.get("SMTP_FROM_EMAIL", "").strip(),
    }
    if not all(settings.values()):
        raise EmailDeliveryError("Email delivery is not configured on the server.")
    try:
        settings["port"] = int(os.environ.get("SMTP_PORT", "587"))
    except ValueError as error:
        raise EmailDeliveryError("SMTP_PORT must be a valid port number.") from error
    return settings


def _send_email(recipient, subject, body):
    settings = _email_config()
    message = EmailMessage()
    message["From"] = settings["sender"]
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(body)
    try:
        if settings["port"] == 465:
            with smtplib.SMTP_SSL(
                    settings["host"], settings["port"], timeout=15,
                    context=ssl.create_default_context()) as smtp:
                smtp.login(settings["user"], settings["password"])
                smtp.send_message(message)
        else:
            with smtplib.SMTP(settings["host"], settings["port"], timeout=15) as smtp:
                smtp.starttls(context=ssl.create_default_context())
                smtp.login(settings["user"], settings["password"])
                smtp.send_message(message)
    except (OSError, smtplib.SMTPException) as error:
        raise EmailDeliveryError("Could not send email. Check the server SMTP settings.") from error


def _issue_one_time_token(db, user_id, kind, lifetime):
    token = _new_token()
    _store_token(db, token, user_id, kind, time.time() + lifetime)
    return token


def _issue_session(db, user_id, session_id=None):
    now = time.time()
    session_id = session_id or str(uuid.uuid4())
    access_token = _new_token()
    _store_token(db, access_token, user_id, "access", now + ACCESS_SECONDS, session_id)
    refresh_token = _new_token()
    _store_token(db, refresh_token, user_id, "refresh", now + SESSION_SECONDS, session_id)
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "Bearer",
        "expires_in": ACCESS_SECONDS,
        "session_id": session_id,
    }


def _create_session(db, user_id):
    now = time.time()
    session_id = str(uuid.uuid4())
    db.execute(
        "INSERT INTO sessions (id, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
        (session_id, user_id, now, now + SESSION_SECONDS),
    )
    return _issue_session(db, user_id, session_id)


def register(db, email, password):
    email = normalize_email(email)
    validate_password(password)
    user_id = str(uuid.uuid4())
    try:
        db.execute(
            "INSERT INTO users (id, email, password_hash) VALUES (?, ?, ?)",
            (user_id, email, PASSWORD_HASHER.hash(password)),
        )
    except sqlite3.IntegrityError as error:
        raise AuthError(409, "An account with this email already exists.") from error
    token = _issue_one_time_token(db, user_id, "verification", VERIFY_SECONDS)
    db.commit()
    _send_email(
        email,
        "Verify your ALPHA AI account",
        f"Your email verification code is:\n\n{token}\n\nThis code expires in 24 hours.",
    )
    return {"message": "Verification code sent. Verify your email before logging in."}


def resend_verification(db, email):
    email = normalize_email(email)
    user = db.execute(
        "SELECT id, email_verified FROM users WHERE email=?", (email,)
    ).fetchone()
    if user and not user[1]:
        token = _issue_one_time_token(db, user[0], "verification", VERIFY_SECONDS)
        db.commit()
        _send_email(
            email,
            "Verify your ALPHA AI account",
            f"Your email verification code is:\n\n{token}\n\nThis code expires in 24 hours.",
        )
    return {"message": "If the account needs verification, a code has been sent."}


def verify_email(db, token):
    if not isinstance(token, str) or not token:
        raise AuthError(400, "A verification code is required.")
    now = time.time()
    row = db.execute(
        """SELECT t.user_id FROM auth_tokens t JOIN users u ON u.id=t.user_id
           WHERE t.token_hash=? AND t.token_type='verification'
           AND t.expires_at>? AND t.consumed_at IS NULL""",
        (_token_hash(token), now),
    ).fetchone()
    if not row:
        raise AuthError(400, "The verification code is invalid or expired.")
    db.execute("UPDATE users SET email_verified=1 WHERE id=?", (row[0],))
    db.execute(
        "UPDATE auth_tokens SET consumed_at=? WHERE token_hash=?",
        (now, _token_hash(token)),
    )
    db.commit()
    return {"message": "Email verified. You can now log in."}


def login(db, email, password):
    email = normalize_email(email)
    if not isinstance(password, str) or not password:
        raise AuthError(400, "Email and password are required.")
    user = db.execute(
        "SELECT id, password_hash, email_verified FROM users WHERE email=?", (email,)
    ).fetchone()
    valid_password = False
    try:
        if user:
            valid_password = PASSWORD_HASHER.verify(user[1], password)
        else:
            PASSWORD_HASHER.hash("constant-time-invalid-login")
    except (VerifyMismatchError, VerificationError):
        valid_password = False
    if not user or not valid_password:
        raise AuthError(401, "Email or password is incorrect.")
    if not user[2]:
        raise AuthError(403, "Verify your email before logging in.")
    tokens = _create_session(db, user[0])
    db.commit()
    return tokens


def authenticate(db, token):
    if not isinstance(token, str) or not token:
        raise AuthError(401, "Authentication is required.")
    now = time.time()
    row = db.execute(
        """SELECT u.id, u.email, u.email_verified, s.id
           FROM auth_tokens t
           JOIN sessions s ON s.id=t.session_id
           JOIN users u ON u.id=t.user_id
           WHERE t.token_hash=? AND t.token_type='access'
             AND t.expires_at>? AND s.expires_at>? AND s.revoked_at IS NULL
             AND u.email_verified=1""",
        (_token_hash(token), now, now),
    ).fetchone()
    if not row:
        raise AuthError(401, "Session is invalid or expired.")
    return {"id": row[0], "email": row[1], "email_verified": bool(row[2])}


def refresh(db, token):
    if not isinstance(token, str) or not token:
        raise AuthError(400, "A refresh token is required.")
    now = time.time()
    row = db.execute(
        """SELECT t.user_id, t.session_id FROM auth_tokens t
           JOIN sessions s ON s.id=t.session_id
           WHERE t.token_hash=? AND t.token_type='refresh' AND t.expires_at>?
             AND s.expires_at>? AND s.revoked_at IS NULL AND t.consumed_at IS NULL""",
        (_token_hash(token), now, now),
    ).fetchone()
    if not row:
        raise AuthError(401, "Session is invalid or expired.")
    changed = db.execute(
        "UPDATE auth_tokens SET consumed_at=? WHERE token_hash=? AND consumed_at IS NULL",
        (now, _token_hash(token)),
    ).rowcount
    if not changed:
        raise AuthError(401, "Session is invalid or expired.")
    result = _issue_session(db, row[0], row[1])
    db.commit()
    return result


def logout(db, token):
    user = authenticate(db, token)
    now = time.time()
    db.execute(
        "UPDATE sessions SET revoked_at=? WHERE id IN "
        "(SELECT session_id FROM auth_tokens WHERE token_hash=? AND token_type='access')",
        (now, _token_hash(token)),
    )
    db.commit()
    return {"message": "Logged out."}


def forgot_password(db, email):
    email = normalize_email(email)
    user = db.execute(
        "SELECT id FROM users WHERE email=? AND email_verified=1", (email,)
    ).fetchone()
    if user:
        token = _issue_one_time_token(db, user[0], "reset", RESET_SECONDS)
        db.commit()
        _send_email(
            email,
            "Reset your ALPHA AI password",
            f"Your password reset code is:\n\n{token}\n\nThis code expires in 1 hour.",
        )
    return {"message": "If a verified account exists, a reset code has been sent."}


def reset_password(db, token, password):
    if not isinstance(token, str) or not token:
        raise AuthError(400, "A password reset code is required.")
    validate_password(password)
    now = time.time()
    row = db.execute(
        """SELECT user_id FROM auth_tokens WHERE token_hash=? AND token_type='reset'
           AND expires_at>? AND consumed_at IS NULL""",
        (_token_hash(token), now),
    ).fetchone()
    if not row:
        raise AuthError(400, "The password reset code is invalid or expired.")
    db.execute(
        "UPDATE users SET password_hash=? WHERE id=?",
        (PASSWORD_HASHER.hash(password), row[0]),
    )
    db.execute("UPDATE sessions SET revoked_at=? WHERE user_id=? AND revoked_at IS NULL",
               (now, row[0]))
    db.execute("UPDATE auth_tokens SET consumed_at=? WHERE token_hash=?",
               (now, _token_hash(token)))
    db.commit()
    return {"message": "Password updated. Please log in again."}


def change_password(db, user_id, current_password, new_password):
    validate_password(new_password)
    row = db.execute(
        "SELECT password_hash FROM users WHERE id=?", (user_id,)
    ).fetchone()
    if not current_password or not PASSWORD_HASHER.verify(row[0], current_password):
        raise AuthError(401, "Current password is incorrect.")
    db.execute(
        "UPDATE users SET password_hash=? WHERE id=?",
        (PASSWORD_HASHER.hash(new_password), user_id),
    )
    db.execute("UPDATE sessions SET revoked_at=? WHERE user_id=? AND revoked_at IS NULL",
               (time.time(), user_id))
    db.commit()
    return {"message": "Password updated. Please log in again."}


def profile(user):
    return {
        "id": user["id"],
        "email": user["email"],
        "email_verified": user["email_verified"],
    }
