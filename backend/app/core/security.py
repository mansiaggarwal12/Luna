"""
LUNA Authentication & Cryptographic Security Utilities
======================================================
Provides standard password hashing via bcrypt and access token generation/validation
via PyJWT with HMAC-SHA256 signatures.
"""

import uuid
import secrets
import hashlib
from typing import Optional, Dict, Any
from datetime import datetime, timedelta, timezone
import jwt
import bcrypt

from backend.app.config import settings


def hash_password(password: str) -> str:
    """
    Hash a plaintext password using bcrypt with automated random salt generation.
    Returns the encoded salt + hash as a UTF-8 string.
    """
    salt = bcrypt.gensalt()
    pw_bytes = password.encode("utf-8")
    hashed = bcrypt.hashpw(pw_bytes, salt)
    return hashed.decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verify a plaintext password against a stored bcrypt hash in constant time.
    Returns True if match, False otherwise.
    """
    try:
        pw_bytes = plain_password.encode("utf-8")
        hash_bytes = hashed_password.encode("utf-8")
        return bcrypt.checkpw(pw_bytes, hash_bytes)
    except Exception:
        return False


def create_access_token(
    user_id: uuid.UUID,
    expires_delta: Optional[timedelta] = None,
) -> str:
    """
    Generate a signed HS256 JWT access token for an authenticated user.

    Args:
        user_id: User UUID stored in 'sub' claim.
        expires_delta: Optional custom lifetime (defaults to settings.ACCESS_TOKEN_EXPIRE_MINUTES).

    Returns:
        Encoded JWT string.
    """
    now = datetime.now(timezone.utc)
    if expires_delta is not None:
        expire = now + expires_delta
    else:
        expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)

    payload: Dict[str, Any] = {
        "sub": str(user_id),
        "iat": now,
        "exp": expire,
    }

    encoded_jwt = jwt.encode(
        payload,
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    return encoded_jwt


def decode_access_token(token: str) -> Dict[str, Any]:
    """
    Decode and validate a JWT access token.

    Args:
        token: Bearer JWT string.

    Returns:
        Decoded token payload claims.

    Raises:
        jwt.ExpiredSignatureError: If token has expired.
        jwt.InvalidTokenError: If token signature or structure is invalid.
    """
    return jwt.decode(
        token,
        settings.JWT_SECRET_KEY,
        algorithms=[settings.JWT_ALGORITHM],
    )


def generate_refresh_token() -> str:
    """
    Generate an unguessable high-entropy URL-safe random string for refresh tokens.
    Provides 256 bits of entropy.
    """
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """
    Compute a SHA-256 cryptographic digest of a token string.
    Ensures refresh tokens are stored in the database in hashed form only.
    """
    return hashlib.sha256(token.encode("utf-8")).hexdigest()

