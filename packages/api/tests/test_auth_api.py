import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from shared.config import settings
from shared.models import User
from shared.security import hash_password


async def _make_user(
    db: AsyncSession,
    email: str = "clinician@test.com",
    password: str = "test-password",
) -> User:
    user = User(
        name="Test Clinician",
        email=email,
        hashed_password=hash_password(password),
        role="clinician",
    )
    db.add(user)
    await db.flush()
    return user


@pytest.fixture
def auth_off():
    """Turn auth off for one test, overriding the autouse fixture."""
    original = settings.auth_enabled
    settings.auth_enabled = False
    yield
    settings.auth_enabled = original


async def test_login_success_sets_cookies(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await _make_user(db_session)

    response = await client.post(
        "/auth/login",
        data={"username": "clinician@test.com", "password": "test-password"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["email"] == "clinician@test.com"
    assert "mars_access" in response.cookies
    assert "mars_refresh" in response.cookies


async def test_login_wrong_password_rejected(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await _make_user(db_session)

    response = await client.post(
        "/auth/login",
        data={"username": "clinician@test.com", "password": "wrong"},
    )

    assert response.status_code == 401


async def test_me_requires_auth(client: AsyncClient) -> None:
    # No cookies sent -> should be rejected
    response = await client.get("/auth/me")
    assert response.status_code == 401


async def test_me_returns_user_when_authenticated(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await _make_user(db_session)

    # Log in - the client stores the cookies and reuses them
    await client.post(
        "/auth/login",
        data={"username": "clinician@test.com", "password": "test-password"},
    )

    response = await client.get("/auth/me")
    assert response.status_code == 200
    assert response.json()["email"] == "clinician@test.com"


async def test_config_reports_auth_enabled(client: AsyncClient) -> None:
    response = await client.get("/config")
    assert response.status_code == 200
    assert response.json()["auth_enabled"] is True


async def test_config_reports_auth_disabled(
    client: AsyncClient, auth_off
) -> None:
    response = await client.get("/config")
    assert response.status_code == 200
    assert response.json()["auth_enabled"] is False


async def test_auth_disabled_acts_as_dev_user(
    client: AsyncClient, db_session: AsyncSession, auth_off
) -> None:
    """With auth off, requests succeed without any cookie."""
    await _make_user(db_session, email=settings.dev_user_email)

    response = await client.get("/auth/me")
    assert response.status_code == 200
    assert response.json()["email"] == settings.dev_user_email


async def test_auth_disabled_without_dev_user_errors(
    client: AsyncClient, auth_off
) -> None:
    """A clear 500 beats a confusing 401 when the dev user is missing."""
    response = await client.get("/auth/me")
    assert response.status_code == 500
    assert settings.dev_user_email in response.json()["detail"]
