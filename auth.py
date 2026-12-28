"""Password hashing and token helpers using Python's standard library."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta

from starlette.requests import Request

PBKDF2_ITERATIONS = 200_000
SESSION_COOKIE_NAME = "carewell_patient_session"
STAFF_SESSION_COOKIE_NAME = "carewell_staff_session"
SESSION_TTL_DAYS = 7


def hash_password(password: str) -> tuple[str, str]:
    """Return (salt_hex, hash_hex) using PBKDF2-HMAC-SHA256."""
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PBKDF2_ITERATIONS,
    )
    return salt.hex(), digest.hex()


def verify_password(password: str, salt_hex: str, expected_hash_hex: str) -> bool:
    """Constant-time password verification."""
    salt = bytes.fromhex(salt_hex)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PBKDF2_ITERATIONS,
    )
    return hmac.compare_digest(digest.hex(), expected_hash_hex)


def generate_session_token() -> tuple[str, str]:
    """Return (token, expires_at_iso)."""
    token = secrets.token_urlsafe(32)
    expires_at = (
        datetime.now() + timedelta(days=SESSION_TTL_DAYS)
    ).replace(microsecond=0).isoformat(sep=" ")
    return token, expires_at


def extract_session_token(
    request: Request,
    cookie_name: str = SESSION_COOKIE_NAME,
) -> str | None:
    """Read session token from HttpOnly cookie OR Authorization: Bearer header."""
    cookie_token = request.cookies.get(cookie_name)
    if cookie_token:
        return cookie_token.strip()

    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip() or None
    return None
