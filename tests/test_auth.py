"""Unit tests for password hashing, JWT issuance/verification, and token expiry."""

import jwt
import pytest

from app.config.settings import Settings
from app.services.auth import (
    InvalidTokenError,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_password_hashing_and_verification():
    """PBKDF2 password hashing validates the matching password and rejects wrong passwords."""
    hashed = hash_password("Naajis@123")
    assert hashed.startswith("pbkdf2_sha256$")
    assert verify_password("Naajis@123", hashed) is True
    assert verify_password("wrong-password", hashed) is False
    assert verify_password("Naajis@123", None) is False
    assert verify_password("Naajis@123", "malformed-hash") is False


def test_jwt_create_and_decode_roundtrip():
    """HS256 JWT roundtrip preserves user_id, email, and role claims."""
    settings = Settings(JWT_SECRET_KEY="unit-test-jwt-secret-key-32bytes!", _env_file=None)
    token, expires_in = create_access_token(
        user_id="user-123",
        email="naajis@gmail.com",
        role="owner",
        settings=settings,
    )
    assert expires_in > 0
    claims = decode_access_token(token, settings=settings)
    assert claims["sub"] == "user-123"
    assert claims["email"] == "naajis@gmail.com"
    assert claims["role"] == "owner"


def test_jwt_rejects_wrong_secret_or_tampered_token():
    """Tokens signed with another key or tampered payloads raise InvalidTokenError."""
    s1 = Settings(JWT_SECRET_KEY="secret-key-one-unit-test-32bytes!", _env_file=None)
    s2 = Settings(JWT_SECRET_KEY="secret-key-two-unit-test-32bytes!", _env_file=None)
    token, _ = create_access_token(
        user_id="user-123",
        email="naajis@gmail.com",
        settings=s1,
    )

    with pytest.raises(InvalidTokenError):
        decode_access_token(token, settings=s2)

    expired = jwt.encode(
        {"sub": "user-123", "email": "naajis@gmail.com", "exp": 1},
        s1.effective_jwt_secret,
        algorithm="HS256",
    )
    with pytest.raises(InvalidTokenError):
        decode_access_token(expired, settings=s1)
