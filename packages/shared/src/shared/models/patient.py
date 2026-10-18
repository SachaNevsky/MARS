# pakcages/shared/src/shared/models/patient.py

import uuid
from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy import Date, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from shared.models.base import Base, TimestampMixin
from shared.models._columns import uuid_pk

if TYPE_CHECKING:
    from shared.models.visit import Visit


class Patient(Base, TimestampMixin):
    __tablename__ = "patients"

    id: Mapped[uuid.UUID] = uuid_pk()
    first_name: Mapped[str] = mapped_column(String(255), nullable=False)
    last_name: Mapped[str] = mapped_column(String(255), nullable=False)
    date_of_birth: Mapped[date] = mapped_column(Date, nullable=False)
    ward: Mapped[str] = mapped_column(String(100), nullable=True)
    participant_code: Mapped[str] = mapped_column(
        String(100), unique=True, nullable=False
    )
    affected_side: Mapped[str | None] = mapped_column(String(10), nullable=True)
    dominant_hand: Mapped[str | None] = mapped_column(String(10), nullable=True)

    visits: Mapped[list["Visit"]] = relationship(
        back_populates="patient", cascade="all, delete-orphan"
    )
