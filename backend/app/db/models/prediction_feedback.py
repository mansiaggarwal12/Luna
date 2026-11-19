"""
LUNA Prediction Feedback Database Model
=======================================
Stores retrospective feedback and actual observed outcomes compared with earlier predictions.

Scope Notice:
This model provides observational storage for analytical evaluation and product metrics.
It does NOT perform automatic model recalibration or online parameter adaptation.
"""

import uuid
from typing import Optional, Dict, Any, TYPE_CHECKING
from datetime import datetime
from sqlalchemy import (
    Float,
    Text,
    DateTime,
    ForeignKey,
    Index,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID, JSONB

from .base import Base, utc_now

if TYPE_CHECKING:
    from .prediction import Prediction
    from .cycle import Cycle


class PredictionFeedback(Base):
    __tablename__ = "prediction_feedback"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    prediction_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("predictions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    actual_cycle_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("cycles.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    feedback_timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
    actual_cycle_length: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )
    actual_ovulation_day: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )
    cycle_length_error: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )
    ovulation_day_error: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )
    notes: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
    )
    metadata_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSONB,
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    # Relationships
    prediction: Mapped["Prediction"] = relationship("Prediction", back_populates="feedbacks")
    actual_cycle: Mapped[Optional["Cycle"]] = relationship("Cycle", back_populates="feedbacks")

    def __repr__(self) -> str:
        return f"<PredictionFeedback id={self.id} prediction_id={self.prediction_id}>"
