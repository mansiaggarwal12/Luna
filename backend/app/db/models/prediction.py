"""
LUNA Prediction Database Model
==============================
Structured persistence representation for LUNA ML prediction results.
Stores all primary prediction attributes in dedicated, queryable columns rather than
relying solely on serialized JSON payloads.
"""

import uuid
from typing import Optional, List, Dict, Any, TYPE_CHECKING
from datetime import datetime
from sqlalchemy import (
    Float,
    Integer,
    Boolean,
    String,
    Text,
    DateTime,
    ForeignKey,
    Index,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID, JSONB

from .base import Base, utc_now

if TYPE_CHECKING:
    from .user import User
    from .prediction_feedback import PredictionFeedback


class Prediction(Base):
    __tablename__ = "predictions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    prediction_timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    # ──────────────────────────────────────────────────────────────────────────
    # Cycle-Length Prediction & Calibrated Bounds
    # ──────────────────────────────────────────────────────────────────────────
    cycle_point: Mapped[float] = mapped_column(Float, nullable=False)
    cycle_lower: Mapped[float] = mapped_column(Float, nullable=False)
    cycle_upper: Mapped[float] = mapped_column(Float, nullable=False)
    cycle_width: Mapped[float] = mapped_column(Float, nullable=False)
    cycle_confidence_level: Mapped[float] = mapped_column(Float, nullable=False)
    cycle_maturity_tier: Mapped[str] = mapped_column(String(32), nullable=False)

    # ──────────────────────────────────────────────────────────────────────────
    # Ovulation (EDO) Prediction & Calibrated Bounds
    # ──────────────────────────────────────────────────────────────────────────
    ovulation_point: Mapped[float] = mapped_column(Float, nullable=False)
    ovulation_lower: Mapped[float] = mapped_column(Float, nullable=False)
    ovulation_upper: Mapped[float] = mapped_column(Float, nullable=False)
    ovulation_width: Mapped[float] = mapped_column(Float, nullable=False)
    ovulation_confidence_level: Mapped[float] = mapped_column(Float, nullable=False)
    ovulation_is_fallback: Mapped[bool] = mapped_column(Boolean, nullable=False)
    ovulation_maturity_tier: Mapped[str] = mapped_column(String(32), nullable=False)

    # ──────────────────────────────────────────────────────────────────────────
    # Joint Prediction Region & Coherence Constraint
    # ──────────────────────────────────────────────────────────────────────────
    joint_cycle_lower: Mapped[float] = mapped_column(Float, nullable=False)
    joint_cycle_upper: Mapped[float] = mapped_column(Float, nullable=False)
    joint_ovulation_lower: Mapped[float] = mapped_column(Float, nullable=False)
    joint_ovulation_upper: Mapped[float] = mapped_column(Float, nullable=False)
    joint_area: Mapped[float] = mapped_column(Float, nullable=False)
    joint_min_implied_luteal: Mapped[float] = mapped_column(Float, nullable=False)
    coherence_constraint_applied: Mapped[bool] = mapped_column(Boolean, nullable=False)
    joint_confidence_level: Mapped[float] = mapped_column(Float, nullable=False)

    # ──────────────────────────────────────────────────────────────────────────
    # Model Provenance & Metadata
    # ──────────────────────────────────────────────────────────────────────────
    model_version: Mapped[str] = mapped_column(String(128), nullable=False)
    calibration_version: Mapped[str] = mapped_column(String(128), nullable=False)
    history_count: Mapped[int] = mapped_column(Integer, nullable=False)
    edo_history_count: Mapped[int] = mapped_column(Integer, nullable=False)
    is_cold_start: Mapped[bool] = mapped_column(Boolean, nullable=False)
    disclaimer: Mapped[str] = mapped_column(
        Text,
        default=(
            "Statistical prediction interval for personal tracking information only. "
            "Not intended for diagnostic use, pregnancy prediction, or contraception."
        ),
        nullable=False,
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
    user: Mapped[Optional["User"]] = relationship("User", back_populates="predictions")
    feedbacks: Mapped[List["PredictionFeedback"]] = relationship(
        "PredictionFeedback",
        back_populates="prediction",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("ix_predictions_user_created_at", "user_id", "created_at"),
        Index("ix_predictions_user_prediction_timestamp", "user_id", "prediction_timestamp"),
    )

    @property
    def input_cycle_ids(self) -> List[str]:
        """Returns the list of cycle UUIDs used as inputs for this prediction."""
        if self.metadata_json and isinstance(self.metadata_json, dict):
            return self.metadata_json.get("input_cycle_ids", [])
        return []

    def __repr__(self) -> str:
        return f"<Prediction id={self.id} user_id={self.user_id} cycle_point={self.cycle_point:.2f}>"
