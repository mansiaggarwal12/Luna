"""
LUNA Cycle Schemas
==================
Pydantic models for cycle observation creation and retrieval.
"""

import uuid
from typing import Optional
from datetime import date, datetime
from pydantic import BaseModel, Field, ConfigDict

from backend.app.db.models.cycle import Cycle


class CycleCreateRequest(BaseModel):
    """
    Request model for logging a completed historical menstrual cycle.
    """
    model_config = ConfigDict(extra="forbid")

    user_id: uuid.UUID = Field(
        ...,
        description="Development user identity boundary to which the cycle belongs.",
        examples=["38cc2635-5e95-4a6b-871f-f102f865cf2e"],
    )
    cycle_number: int = Field(
        ...,
        gt=0,
        description="Sequential 1-based index of the cycle. Must be unique per user.",
        examples=[1],
    )
    cycle_length: float = Field(
        ...,
        description="Total completed cycle duration in days (supported bounds: 14.0d - 70.0d).",
        examples=[28.0],
    )
    ovulation_day: Optional[float] = Field(
        default=None,
        description="Monitor-estimated day of ovulation (EDO) in days from cycle onset, if logged.",
        examples=[14.0],
    )
    menses_length: Optional[float] = Field(
        default=None,
        description="Duration of menses bleeding in days, if logged.",
        examples=[5.0],
    )
    start_date: Optional[date] = Field(
        default=None,
        description="Optional date for cycle onset.",
        examples=["2026-01-01"],
    )


class CycleUpdateRequest(BaseModel):
    """
    Request model for updating an existing historical menstrual cycle observation.
    """
    model_config = ConfigDict(extra="forbid")

    cycle_number: Optional[int] = Field(
        default=None,
        gt=0,
        description="Sequential 1-based index of the cycle. Must be unique per user.",
        examples=[1],
    )
    cycle_length: Optional[float] = Field(
        default=None,
        description="Total completed cycle duration in days (supported bounds: 14.0d - 70.0d).",
        examples=[28.0],
    )
    ovulation_day: Optional[float] = Field(
        default=None,
        description="Monitor-estimated day of ovulation (EDO) in days from cycle onset, if logged.",
        examples=[14.0],
    )
    menses_length: Optional[float] = Field(
        default=None,
        description="Duration of menses bleeding in days, if logged.",
        examples=[5.0],
    )
    start_date: Optional[date] = Field(
        default=None,
        description="Optional date for cycle onset.",
        examples=["2026-01-01"],
    )


class CycleResponse(BaseModel):
    """
    Response model representing a persisted cycle observation.
    """
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID = Field(..., description="Unique cycle observation identifier.")
    user_id: uuid.UUID = Field(..., description="Referenced user identifier.")
    cycle_number: int = Field(..., description="Sequential cycle index.")
    cycle_length: float = Field(..., description="Total completed cycle duration in days.")
    ovulation_day: Optional[float] = Field(default=None, description="Estimated ovulation day, if observed.")
    menses_length: Optional[float] = Field(default=None, description="Menses duration in days, if logged.")
    start_date: Optional[date] = Field(default=None, description="Cycle onset date, if logged.")
    created_at: datetime = Field(..., description="Timestamp of record creation.")
    updated_at: datetime = Field(..., description="Timestamp of last update.")

    @classmethod
    def from_db_record(cls, cycle: Cycle) -> "CycleResponse":
        """Construct response model from SQLAlchemy Cycle instance."""
        return cls(
            id=cycle.id,
            user_id=cycle.user_id,
            cycle_number=cycle.cycle_number,
            cycle_length=cycle.cycle_length,
            ovulation_day=cycle.ovulation_day,
            menses_length=cycle.menses_length,
            start_date=cycle.start_date,
            created_at=cycle.created_at,
            updated_at=cycle.updated_at,
        )
