# packages/api/app/main.py

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from shared.database import get_db
from app.routers import analyses, auth, exports, patients, visits

from shared.config import settings
from app.routers import config

if not settings.auth_enabled:
    print(
        "WARNING: authentication is DISABLED. Every request acts as "
        f"{settings.dev_user_email}. Do not use this outside development.",
        flush=True,
    )

app = FastAPI(title="MARS API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(patients.router)
app.include_router(visits.router)
app.include_router(analyses.router)
app.include_router(analyses.patient_analyses_router)
app.include_router(config.router)
app.include_router(exports.router)

@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/db-check")
async def db_check(db: AsyncSession = Depends(get_db)) -> dict[str, str]:
    result = await db.execute(text("SELECT 1"))
    value = result.scalar_one()
    return {"database": "connected", "result": str(value)}
