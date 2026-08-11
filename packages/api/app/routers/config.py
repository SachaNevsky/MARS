from fastapi import APIRouter
from pydantic import BaseModel

from shared.config import settings

router = APIRouter(tags=["config"])


class AppConfig(BaseModel):
    auth_enabled: bool


@router.get("/config", response_model=AppConfig)
async def get_config() -> AppConfig:
    """Public: the frontend needs this before it can authenticate."""
    return AppConfig(auth_enabled=settings.auth_enabled)
