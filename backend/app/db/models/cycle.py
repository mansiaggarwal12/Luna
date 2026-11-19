"""
LUNA Menstrual Cycle Database Model
===================================
Represents completed historical menstrual cycle observations belonging to a user.

Validation Notice:
The cycle length constraint (14.0d <= cycle_length <= 70.0d) and ovulation precedence
are application-level input validation / data-quality constraints intended to reject
malformed, impossible, or unsupported observations. They are engineering rules and are
not clinical diagnostic thresholds or claims about biological normality.
"""

import uuid
from typing import Optional, List, TYPE_CHECKING
from datetime import date, datetime
from sqlalchemy import (
    Integer,
    Float,
    Date,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    Index,
    CheckConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID

from .base import Base, utc_now

if TYPE_CHECKING:
    from .user import User
    from .prediction_feedback import PredictionFeedback


class Cycle(Base):
    __tablename__ = "cycles"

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
    cycle_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )
    cycle_length: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )
    ovulation_day: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )
    menses_length: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )
    start_date: Mapped[Optional[date]] = mapped_column(
        Date,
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

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="cycles")
    feedbacks: Mapped[List["PredictionFeedback"]] = relationship(
        "PredictionFeedback",
        back_populates="actual_cycle",
    )

    __table_args__ = (
        UniqueConstraint("user_id", "cycle_number", name="uq_cycles_user_cycle_number"),
        Index("ix_cycles_user_cycle_number", "user_id", "cycle_number"),
        # Application-level data quality bounds (engineering rules, not biological claims)
        CheckConstraint(
            "cycle_length >= 14.0 AND cycle_length <= 70.0",
            name="ck_cycles_cycle_length_bounds",
        ),
        CheckConstraint(
            "ovulation_day IS NULL OR (ovulation_day >= 5.0 AND ovulation_day < cycle_length)",
            name="ck_cycles_ovulation_precedence",
        ),
        CheckConstraint(
            "menses_length IS NULL OR (menses_length >= 1.0 AND menses_length <= 15.0)",
            name="ck_cycles_menses_bounds",
        ),
    )

    def __repr__(self) -> str:
        return f"<Cycle id={self.id} user_id={self.user_id} cycle_number={self.cycle_number}>"
