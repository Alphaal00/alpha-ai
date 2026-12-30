"""Application-layer authenticated encryption for ALPHA tenant records.

Keys are supplied by the deployment secret manager as a JSON keyring.
The database stores only ciphertext, nonce, and key version.
"""
import base64
import binascii
import json
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

NONCE_BYTES = 12
KEY_BYTES = 32
ALLOWED_RECORD_TYPES = {"memory", "conversation", "note", "file_metadata"}


class AlphaCryptoError(RuntimeError):
    """Raised when encryption configuration or authenticated decryption fails."""


def _aad(user_id: str, record_type: str, key_version: int) -> bytes:
    if not isinstance(user_id, str) or not user_id or len(user_id) > 256:
        raise AlphaCryptoError("A valid tenant user_id is required.")
    if record_type not in ALLOWED_RECORD_TYPES:
        raise AlphaCryptoError("Unsupported ALPHA record type.")
    if not isinstance(key_version, int) or key_version < 1:
        raise AlphaCryptoError("Invalid encryption key version.")
    return f"ALPHA-SECURE-RECORD|{user_id}|{record_type}|{key_version}".encode("utf-8")


def load_keyring(environ=None):
    """Load a versioned base64 keyring from ALPHA_ENCRYPTION_KEYS."""
    env = os.environ if environ is None else environ
    raw = env.get("ALPHA_ENCRYPTION_KEYS", "")
    if not raw:
        raise AlphaCryptoError("ALPHA_ENCRYPTION_KEYS is not configured.")
    try:
        values = json.loads(raw)
    except (TypeError, json.JSONDecodeError) as exc:
        raise AlphaCryptoError("ALPHA_ENCRYPTION_KEYS must be a JSON object.") from exc
    if not isinstance(values, dict) or not values:
        raise AlphaCryptoError("The ALPHA encryption keyring is empty.")
    keyring = {}
    for version_text, encoded in values.items():
        try:
            version = int(version_text)
            key = base64.b64decode(encoded, validate=True)
        except (ValueError, TypeError, binascii.Error) as exc:
            raise AlphaCryptoError("Invalid ALPHA encryption keyring entry.") from exc
        if version < 1 or len(key) != KEY_BYTES:
            raise AlphaCryptoError("Each ALPHA key must be 32 bytes and have a positive version.")
        keyring[version] = key
    try:
        active_version = int(env.get("ALPHA_ENCRYPTION_ACTIVE_VERSION", ""))
    except (TypeError, ValueError) as exc:
        raise AlphaCryptoError("ALPHA_ENCRYPTION_ACTIVE_VERSION is required.") from exc
    if active_version not in keyring:
        raise AlphaCryptoError("The active ALPHA encryption key version is unavailable.")
    return keyring, active_version


def encrypt_bytes(plaintext: bytes, *, user_id: str, record_type: str, environ=None):
    """Return (ciphertext, nonce, key_version); nonce must never be reused per key."""
    if not isinstance(plaintext, bytes):
        raise TypeError("plaintext must be bytes")
    keyring, version = load_keyring(environ)
    nonce = os.urandom(NONCE_BYTES)
    ciphertext = AESGCM(keyring[version]).encrypt(
        nonce, plaintext, _aad(user_id, record_type, version)
    )
    return ciphertext, nonce, version


def decrypt_bytes(ciphertext: bytes, nonce: bytes, key_version: int, *,
                  user_id: str, record_type: str, environ=None):
    """Authenticate and decrypt a record only in its original tenant/type context."""
    if not isinstance(ciphertext, bytes) or not isinstance(nonce, bytes):
        raise TypeError("ciphertext and nonce must be bytes")
    if len(nonce) != NONCE_BYTES:
        raise AlphaCryptoError("Invalid AES-GCM nonce length.")
    keyring, _ = load_keyring(environ)
    key = keyring.get(key_version)
    if key is None:
        raise AlphaCryptoError("The required ALPHA encryption key version is unavailable.")
    try:
        return AESGCM(key).decrypt(
            nonce, ciphertext, _aad(user_id, record_type, key_version)
        )
    except Exception as exc:
        # Do not reveal whether the key, tenant, type, nonce, or ciphertext was wrong.
        raise AlphaCryptoError("ALPHA record authentication failed.") from exc


def encrypt_text(plaintext: str, *, user_id: str, record_type: str, environ=None):
    if not isinstance(plaintext, str):
        raise TypeError("plaintext must be str")
    return encrypt_bytes(plaintext.encode("utf-8"), user_id=user_id,
                         record_type=record_type, environ=environ)


def decrypt_text(ciphertext: bytes, nonce: bytes, key_version: int, *,
                 user_id: str, record_type: str, environ=None):
    try:
        return decrypt_bytes(ciphertext, nonce, key_version, user_id=user_id,
                             record_type=record_type, environ=environ).decode("utf-8")
    except UnicodeDecodeError as exc:
        raise AlphaCryptoError("Decrypted ALPHA record is not valid UTF-8.") from exc
