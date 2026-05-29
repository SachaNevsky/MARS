import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Annotated

import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import CurrentUser
from app.config import settings
from app.database import get_db
from shared.models import RefreshToken, User
from shared.schemas import (
    AccessTokenResponse,
    LoginRequest,
    RefreshRequest,
    TokenPair,
    UserRead,
)
from shared.security import (
    create_token,
    decode_token,
    hash_refresh_token,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])


async def _issue_refresh_token(
    user_id: uuid.UUID, db: AsyncSession
) -> str:
    """Generate a refresh token, store its hash, return the raw token."""
    raw = secrets.token_urlsafe(64)
    expires_at = datetime.now(timezone.utc) + timedelta(
        days=settings.refresh_token_days
    )
    db.add(
        RefreshToken(
            user_id=user_id,
            token_hash=hash_refresh_token(raw),
            expires_at=expires_at,
            revoked=False,
        )
    )
    return raw


@router.post("/login", response_model=TokenPair)
async def login(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TokenPair:
    # OAuth2 password flow uses `username` for the identifier; we treat it as email.
    result = await db.execute(select(User).where(User.email == form_data.username))
    user = result.scalar_one_or_none()

    # Same error for "no such user" and "wrong password" - don't leak
    # which emails exist in the system.
    if user is None or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )

    access = create_token(
        user.id,
        token_type="access",
        expires_in=timedelta(minutes=settings.access_token_minutes),
        secret=settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    refresh = await _issue_refresh_token(user.id, db)
    await db.commit()

    return TokenPair(access_token=access, refresh_token=refresh)


@router.post("/refresh", response_model=AccessTokenResponse)
async def refresh(
    data: RefreshRequest, db: Annotated[AsyncSession, Depends(get_db)]
) -> AccessTokenResponse:
    invalid = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired refresh token",
    )

    # 1. Look up the refresh token by its hash
    token_hash = hash_refresh_token(data.refresh_token)
    result = await db.execute(
        select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    )
    stored = result.scalar_one_or_none()
    if stored is None or stored.revoked:
        raise invalid

    # 2. Check it hasn't expired
    if stored.expires_at < datetime.now(timezone.utc):
        raise invalid

    # 3. Issue a new access token (refresh token unchanged)
    access = create_token(
        stored.user_id,
        token_type="access",
        expires_in=timedelta(minutes=settings.access_token_minutes),
        secret=settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    return AccessTokenResponse(access_token=access)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    data: RefreshRequest, db: Annotated[AsyncSession, Depends(get_db)]
) -> None:
    """Revoke the given refresh token. Idempotent - silent if unknown."""
    token_hash = hash_refresh_token(data.refresh_token)
    result = await db.execute(
        select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    )
    stored = result.scalar_one_or_none()
    if stored is not None:
        stored.revoked = True
        await db.commit()


@router.get("/me", response_model=UserRead)
async def me(current_user: CurrentUser) -> User:
    return current_user
