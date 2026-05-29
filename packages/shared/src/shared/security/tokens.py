import hashlib
import uuid
from datetime import datetime, timedelta, timezone
from typing import Literal

import jwt

TokenType = Literal["access", "refresh"]


def create_token(
    user_id: uuid.UUID,
    token_type: TokenType,
    expires_in: timedelta,
    secret: str,
    algorithm: str = "HS256",
) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "type": token_type,
        "iat": int(now.timestamp()),
        "exp": int((now + expires_in).timestamp()),
    }
    return jwt.encode(payload, secret, algorithm=algorithm)


def decode_token(
    token: str,
    expected_type: TokenType,
    secret: str,
    algorithm: str = "HS256",
) -> uuid.UUID:
    payload = jwt.decode(token, secret, algorithms=[algorithm])
    if payload.get("type") != expected_type:
        raise jwt.InvalidTokenError(
            f"Expected token type '{expected_type}', got '{payload.get('type')}'"
        )
    sub = payload.get("sub")
    if not sub:
        raise jwt.InvalidTokenError("Token missing 'sub' claim")
    return uuid.UUID(sub)


def hash_refresh_token(token: str) -> str:
    """Deterministic SHA-256 hash for storing refresh tokens in the DB.

    Refresh tokens are already 256-bit random values, so we don't need a
    slow hash like Argon2 - we need a fast deterministic one so the DB can
    look up tokens by their hash on each refresh request.
    """
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
