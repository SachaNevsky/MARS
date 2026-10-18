# packages/api/tests/conftest.py

from collections.abc import AsyncGenerator
from typing import Any

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from shared.config import settings
from shared.database import get_db
from app.main import app
from shared.models import Base

import pytest


def _test_database_url() -> str:
    url = settings.database_url
    base, _, _db = url.rpartition("/")
    return f"{base}/mars_test"


# Everything function-scoped: each test gets its own engine, connection,
# transaction, and event loop - no cross-loop sharing, which is what caused
# the asyncpg "different loop" errors.
@pytest_asyncio.fixture
async def engine() -> AsyncGenerator[Any]:
    eng = create_async_engine(_test_database_url())
    # Ensure the schema exists. create_all is a no-op if tables already exist,
    # so this is cheap after the first run. Data isolation comes from the
    # per-test transaction rollback below, not from dropping tables.
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    await eng.dispose()


@pytest_asyncio.fixture
async def db_session(engine: Any) -> AsyncGenerator[AsyncSession]:
    async with engine.connect() as connection:
        transaction = await connection.begin()
        session_local = async_sessionmaker(
            bind=connection, expire_on_commit=False, class_=AsyncSession
        )
        session = session_local()
        try:
            yield session
        finally:
            await session.close()
            await transaction.rollback()


@pytest_asyncio.fixture
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient]:
    async def override_get_db() -> AsyncGenerator[AsyncSession]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport, base_url="http://test"
    ) as ac:
        yield ac
    app.dependency_overrides.clear()


# --- Convenience fixtures for authenticated tests ---

from shared.models import User  # noqa: E402
from shared.security import hash_password  # noqa: E402

TEST_USER_EMAIL = "clinician@test.com"
TEST_USER_PASSWORD = "test-password-1234"


@pytest_asyncio.fixture
async def test_user(db_session: AsyncSession) -> User:
    """A clinician persisted in the test transaction."""
    user = User(
        name="Test Clinician",
        email=TEST_USER_EMAIL,
        hashed_password=hash_password(TEST_USER_PASSWORD),
        role="clinician",
    )
    db_session.add(user)
    await db_session.flush()  # assigns id, stays within the rolled-back tx
    return user


@pytest_asyncio.fixture
async def auth_client(
    client: AsyncClient, test_user: User
) -> AsyncClient:
    """A client already logged in as test_user (cookies set)."""
    response = await client.post(
        "/auth/login",
        data={
            "username": TEST_USER_EMAIL,
            "password": TEST_USER_PASSWORD,
        },
    )
    assert response.status_code == 200, "auth_client login failed"
    return client

@pytest.fixture(autouse=True)
def _force_auth_enabled():
    """Tests cover the real auth path, whatever the local .env says."""
    original = settings.auth_enabled
    settings.auth_enabled = True
    yield
    settings.auth_enabled = original