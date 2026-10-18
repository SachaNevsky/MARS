# packages/shared/src/shared/models/visit.py

import uuid
from datetime import date as date_type
from typing import TYPE_CHECKING

from sqlalchemy import Date, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from shared.models.base import Base, TimestampMixin
from shared.models._columns import uuid_pk

if TYPE_CHECKING:
    from shared.models.patient import Patient
    from shared.models.user import User
    from shared.models.analysis import Analysis

class Visit(Base, TimestampMixin):
    __tablename__ = "visits"

    id: Mapped[uuid.UUID] = uuid_pk()
    patient_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("patients.id"), nullable=False
    )
    clinician_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id"), nullable=False
    )
    date: Mapped[date_type] = mapped_column(Date, nullable=False)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")

    patient: Mapped["Patient"] = relationship(back_populates="visits")
    clinician: Mapped["User"] = relationship(back_populates="visits", lazy="selectin")
    analyses: Mapped[list["Analysis"]] = relationship(
        back_populates="visit", cascade="all, delete-orphan"
    )

    @property
    def clinician_name(self) -> str:
        return self.clinician.name
