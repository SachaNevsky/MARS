# packages/shared/src/shared/schemas/analysis.py

import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

AnalysisPhase = Literal["pre", "post"]

Tag = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)
]


class ResultRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    kinematics_json: Any
    summary_json: Any | None = None


class AnalysisAnnotations(BaseModel):
    """Clinician annotations on an analysis.

    `phase` says whether it was recorded before or after an intervention,
    `tags` holds quick-pick labels and `notes` is free text.
    """

    phase: AnalysisPhase | None = None
    tags: list[Tag] = Field(default_factory=list, max_length=20)
    notes: str = Field(default="", max_length=2000)

    @field_validator("tags")
    @classmethod
    def _remove_duplicate_tags(cls, tags: list[str]) -> list[str]:
        return list(dict.fromkeys(tags))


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
    phase: AnalysisPhase | None
    tags: list[str]
    notes: str
    result: ResultRead | None = None