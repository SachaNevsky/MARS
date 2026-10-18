# packages/shared/src/shared/schemas/visit.py

import uuid
from datetime import date as date_type
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class VisitBase(BaseModel):
    date: date_type
    notes: str = ""


# clinician_id comes from the logged-in user (not the client).
# patient_id comes from the URL path (not the body).
class VisitCreate(VisitBase):
    pass


class VisitUpdate(BaseModel):
    date: date_type | None = None
    notes: str | None = None


class VisitRead(VisitBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    patient_id: uuid.UUID
    clinician_id: uuid.UUID
    clinician_name: str
    created_at: datetime
    updated_at: datetime
