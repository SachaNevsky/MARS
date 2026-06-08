from collections.abc import AsyncGenerator
from typing import Any

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.config import settings
from app.database import get_db
from app.main import app
from shared.models import Base


def _test_database_url() -> str:
    url = settings.database_url
    base, _, _db = url.rpartition("/")
    return f"{base}/mars_test"


# Everything function-scoped: each test gets its own engine, connection,
# transaction, and event loop — no cross-loop sharing, which is what caused
# the asyncpg "different loop" errors.
@pytest_asyncio.fixture
async def engine() -> AsyncGenerator[Any]:
    eng = create_async_engine(_test_database_url())
    # Ensure the schema exists. create_all is a no-op if tables already exist,
    # so this is cheap after the first run. Data isolation comes from the
    # per-test transaction rollback below, not from dropping tables.
    async with eng.begin() as conn:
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
