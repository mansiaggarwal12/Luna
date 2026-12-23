"""
LUNA Period Log Database Model
==============================
Persists calendar-first menstrual bleeding ranges (start_date, end_date)
recorded directly by the user on the interactive cycle calendar.
"""

import uuid
from typing import Optional, TYPE_CHECKING
from datetime import date, datetime
from sqlalchemy import Date, DateTime, ForeignKey, String, CheckConstraint, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID

from .base import Base, utc_now

if TYPE_CHECKING:
    from .user import User
    from .cycle import Cycle


class PeriodLog(Base):
    __tablename__ = "period_logs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    start_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
    )
    end_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
    )
    completed_cycle_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("cycles.id", ondelete="SET NULL"),
        nullable=True,
    )
    notes: Mapped[Optional[str]] = mapped_column(
        String(300),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
    )

    user: Mapped["User"] = relationship("User", back_populates="period_logs")
    completed_cycle: Mapped[Optional["Cycle"]] = relationship("Cycle")

    __table_args__ = (
        Index("ix_period_logs_user_start", "user_id", "start_date"),
        CheckConstraint("end_date >= start_date", name="ck_period_logs_date_order"),
    )

    def __repr__(self) -> str:
        return f"<PeriodLog id={self.id} user_id={self.user_id} {self.start_date}..{self.end_date}>"
