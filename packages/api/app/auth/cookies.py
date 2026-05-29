from typing import Literal

from fastapi import Response

from app.config import settings

ACCESS_COOKIE = "mars_access"
REFRESH_COOKIE = "mars_refresh"

# Refresh cookie scoped to /auth so it's only sent to auth endpoints.
# Reduces exposure — most API calls don't see the refresh token at all.
_REFRESH_PATH = "/auth"
_ACCESS_PATH = "/"


def _samesite() -> Literal["lax", "strict", "none"]:
    val = settings.cookie_samesite.lower()
    if val in ("lax", "strict", "none"):
        return val  # type: ignore[return-value]
    return "lax"


def set_access_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=ACCESS_COOKIE,
        value=token,
        max_age=settings.access_token_minutes * 60,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=_samesite(),
        path=_ACCESS_PATH,
    )


def set_refresh_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=REFRESH_COOKIE,
        value=token,
        max_age=settings.refresh_token_days * 24 * 60 * 60,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=_samesite(),
        path=_REFRESH_PATH,
    )


def clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(ACCESS_COOKIE, path=_ACCESS_PATH)
    response.delete_cookie(REFRESH_COOKIE, path=_REFRESH_PATH)
