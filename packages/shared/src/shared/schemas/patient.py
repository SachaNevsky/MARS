# packages/shared/src/shared/schemas/patient.py

import uuid
from datetime import date, datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict

Side = Literal["left", "right"]

class PatientBase(BaseModel):
    first_name: str
    last_name: str
    date_of_birth: date
    ward: str | None = None
    participant_code: str
    affected_side: Side | None = None
    dominant_hand: Side | None = None

class PatientCreate(PatientBase):
    pass

class PatientUpdate(BaseModel):
    first_name: str | None = None
    last_name: str | None = None
    date_of_birth: date | None = None
    ward: str | None = None
    participant_code: str | None = None
    affected_side: Side | None = None
    dominant_hand: Side | None = None

class PatientRead(PatientBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime
    updated_at: datetime
