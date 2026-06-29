from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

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
    await db.flush()  # assigns id within the transaction, no commit needed
    return user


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
    # No cookies sent → should be rejected.
    response = await client.get("/auth/me")
    assert response.status_code == 401


async def test_me_returns_user_when_authenticated(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await _make_user(db_session)

    # Log in - the client stores the cookies and reuses them.
    await client.post(
        "/auth/login",
        data={"username": "clinician@test.com", "password": "test-password"},
    )

    response = await client.get("/auth/me")
    assert response.status_code == 200
    assert response.json()["email"] == "clinician@test.com"
