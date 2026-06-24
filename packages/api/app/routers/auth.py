import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Annotated

import jwt
from fastapi import APIRouter, Cookie, Depends, HTTPException, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.cookies import (
    REFRESH_COOKIE,
    clear_auth_cookies,
    set_access_cookie,
    set_refresh_cookie,
)
from app.auth.dependencies import CurrentUser
from shared.config import settings
from shared.database import get_db
from shared.models import RefreshToken, User
from shared.schemas import UserRead
from shared.security import (
    create_token,
    hash_refresh_token,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])


async def _issue_refresh_token(
    user_id: uuid.UUID, db: AsyncSession
) -> str:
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


def _new_access_token(user_id: uuid.UUID) -> str:
    return create_token(
        user_id,
        token_type="access",
        expires_in=timedelta(minutes=settings.access_token_minutes),
        secret=settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )


@router.post("/login", response_model=UserRead)
async def login(
    response: Response,
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    result = await db.execute(select(User).where(User.email == form_data.username))
    user = result.scalar_one_or_none()

    if user is None or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )

    access = _new_access_token(user.id)
    refresh = await _issue_refresh_token(user.id, db)
    await db.commit()

    set_access_cookie(response, access)
    set_refresh_cookie(response, refresh)
    return user


@router.post("/refresh", status_code=status.HTTP_204_NO_CONTENT)
async def refresh(
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
    mars_refresh: Annotated[str | None, Cookie(alias=REFRESH_COOKIE)] = None,
) -> None:
    invalid = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired refresh token",
    )
    if mars_refresh is None:
        raise invalid

    token_hash = hash_refresh_token(mars_refresh)
    result = await db.execute(
        select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    )
    stored = result.scalar_one_or_none()
    if stored is None or stored.revoked:
        raise invalid
    if stored.expires_at < datetime.now(timezone.utc):
        raise invalid

    set_access_cookie(response, _new_access_token(stored.user_id))


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
    mars_refresh: Annotated[str | None, Cookie(alias=REFRESH_COOKIE)] = None,
) -> None:
    """Revoke the refresh token (if present) and clear both cookies."""
    if mars_refresh is not None:
        token_hash = hash_refresh_token(mars_refresh)
        result = await db.execute(
            select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        )
        stored = result.scalar_one_or_none()
        if stored is not None:
            stored.revoked = True
            await db.commit()

    clear_auth_cookies(response)


@router.get("/me", response_model=UserRead)
async def me(current_user: CurrentUser) -> User:
    return current_user