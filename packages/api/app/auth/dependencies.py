# packages/api/app/auth/dependencies.py

from typing import Annotated

import jwt
from fastapi import Cookie, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.cookies import ACCESS_COOKIE
from shared.config import settings
from shared.database import get_db
from shared.models import User
from shared.security import decode_token


async def get_current_user(
    db: Annotated[AsyncSession, Depends(get_db)],
    mars_access: Annotated[str | None, Cookie(alias=ACCESS_COOKIE)] = None,
) -> User:
    credentials_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated",
    )

    # Auth disabled: act as the seeded development user, so the app behaves
    # as though someone is logged in without anyone signing in.
    if not settings.auth_enabled:
        user = await db.scalar(
            select(User).where(User.email == settings.dev_user_email)
        )
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=(
                    f"Auth is disabled but the development user "
                    f"{settings.dev_user_email} does not exist. "
                    "Run ./scripts/setup.sh to seed it."
                ),
            )
        return user

    if mars_access is None:
        raise credentials_error

    try:
        user_id = decode_token(
            mars_access,
            expected_type="access",
            secret=settings.jwt_secret,
            algorithm=settings.jwt_algorithm,
        )
    except jwt.InvalidTokenError:
        raise credentials_error

    user = await db.get(User, user_id)
    if user is None:
        raise credentials_error
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
