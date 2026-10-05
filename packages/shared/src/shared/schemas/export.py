# packages/shared/src/shared/schemas/export.py

import uuid

from pydantic import BaseModel, Field


class ExportRequest(BaseModel):
    """Options for generating a patient PDF export.
    """

    visit_id: uuid.UUID | None = None
    timezone: str = Field(default="UTC", max_length=64)