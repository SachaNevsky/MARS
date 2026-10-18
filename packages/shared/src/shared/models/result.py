# packages/shared/src/shared/models/result.py

import uuid
from typing import TYPE_CHECKING, Any

from sqlalchemy import ForeignKey
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from shared.models.base import Base, TimestampMixin
from shared.models._columns import uuid_pk

if TYPE_CHECKING:
    from shared.models.analysis import Analysis


class Result(Base, TimestampMixin):
    __tablename__ = "results"

    id: Mapped[uuid.UUID] = uuid_pk()
    analysis_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("analyses.id"), unique=True, nullable=False
    )
    kinematics_json: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    summary_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    analysis: Mapped["Analysis"] = relationship(back_populates="result")
