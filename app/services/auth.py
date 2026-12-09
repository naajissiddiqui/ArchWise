"""Password hashing and HS256 JWT token utilities for ArchWise."""

import base64
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import jwt

from app.config.settings import Settings, get_settings

_PBKDF2_SCHEME = "pbkdf2_sha256"
_PBKDF2_ITERATIONS = 210_000


class InvalidTokenError(ValueError):
    """Raised when a bearer JWT token is missing, expired, or fails verification."""


def hash_password(password: str) -> str:
    """Hash a plaintext password using PBKDF2-HMAC-SHA256 with a random 16-byte salt."""
    if not password:
        raise ValueError("Password cannot be empty.")
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        _PBKDF2_ITERATIONS,
    )
    salt_b64 = base64.b64encode(salt).decode("ascii")
    digest_b64 = base64.b64encode(digest).decode("ascii")
    return f"{_PBKDF2_SCHEME}${_PBKDF2_ITERATIONS}${salt_b64}${digest_b64}"


def verify_password(password: str, stored_hash: Optional[str]) -> bool:
    """Verify a plaintext password against a stored PBKDF2-HMAC-SHA256 hash."""
    if not password or not stored_hash:
        return False
    try:
        scheme, iter_str, salt_b64, expected_b64 = stored_hash.split("$", 3)
        if scheme != _PBKDF2_SCHEME:
            return False
        iterations = int(iter_str)
        salt = base64.b64decode(salt_b64.encode("ascii"))
        expected = base64.b64decode(expected_b64.encode("ascii"))
    except (ValueError, TypeError):
        return False

    candidate = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        iterations,
    )
    return hmac.compare_digest(candidate, expected)


def create_access_token(
    *,
    user_id: str,
    email: str,
    role: str = "architect",
    settings: Optional[Settings] = None,
) -> tuple[str, int]:
    """Create a signed JWT access token and return (token, expires_in_seconds)."""
    cfg = settings or get_settings()
    now = datetime.now(timezone.utc)
    expires_minutes = max(5, cfg.jwt_access_token_expire_minutes)
    expires_delta = timedelta(minutes=expires_minutes)
    exp = now + expires_delta

    payload: dict[str, Any] = {
        "sub": user_id,
        "email": email.strip().lower(),
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
        "iss": cfg.app_name,
    }
    token = jwt.encode(
        payload,
        cfg.effective_jwt_secret,
        algorithm=cfg.jwt_algorithm,
    )
    return token, int(expires_delta.total_seconds())


def decode_access_token(
    token: str,
    settings: Optional[Settings] = None,
) -> dict[str, Any]:
    """Decode and validate an ArchWise JWT access token."""
    cfg = settings or get_settings()
    try:
        payload = jwt.decode(
            token,
            cfg.effective_jwt_secret,
            algorithms=[cfg.jwt_algorithm],
            options={"require": ["sub", "email", "exp"]},
        )
    except jwt.PyJWTError as exc:
        raise InvalidTokenError(f"Invalid or expired authentication token: {exc}") from exc

    if not payload.get("sub") or not payload.get("email"):
        raise InvalidTokenError("Authentication token is missing required user claims.")
    return payload
