from typing import Literal

from fastapi import Response

from shared.config import settings

ACCESS_COOKIE = "mars_access"
REFRESH_COOKIE = "mars_refresh"

# Both cookies use root path. Path-scoping the refresh cookie to /auth was
# intended as defense-in-depth, but it breaks when a proxy (Vite in dev,
# Nginx in prod) prefixes requests with /api — the browser then refuses
# to send the cookie. Since the cookie is httpOnly + same-origin + SameSite,
# the practical security difference is negligible.
_COOKIE_PATH = "/"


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
        path=_COOKIE_PATH,
    )


def set_refresh_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=REFRESH_COOKIE,
        value=token,
        max_age=settings.refresh_token_days * 24 * 60 * 60,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=_samesite(),
        path=_COOKIE_PATH,
    )


def clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(ACCESS_COOKIE, path=_COOKIE_PATH)
    response.delete_cookie(REFRESH_COOKIE, path=_COOKIE_PATH)
