import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from shared.models.base import Base, TimestampMixin
from shared.models._columns import uuid_pk

if TYPE_CHECKING:
    from shared.models.visit import Visit
    from shared.models.result import Result


class Analysis(Base, TimestampMixin):
    __tablename__ = "analyses"
    __table_args__ = (
        UniqueConstraint(
            "visit_id", "action", "hand", name="uq_analysis_visit_action_hand"
        ),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    visit_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("visits.id"), nullable=False
    )
    video_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    action: Mapped[str] = mapped_column(String(50), nullable=False)
    hand: Mapped[str] = mapped_column(String(10), nullable=False)
    keep_video: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    status: Mapped[str] = mapped_column(
        String(50), nullable=False, default="queued"
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    visit: Mapped["Visit"] = relationship(back_populates="analyses")
    result: Mapped["Result | None"] = relationship(
        back_populates="analysis", cascade="all, delete-orphan"
    )
    
