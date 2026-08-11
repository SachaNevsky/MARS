import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class ResultRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    kinematics_json: Any
    summary_json: Any | None = None


class AnalysisRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    visit_id: uuid.UUID
    action: str
    hand: str
    number: int
    keep_video: bool
    status: str
    error_message: str | None
    created_at: datetime
    completed_at: datetime | None
    result: ResultRead | None = None
