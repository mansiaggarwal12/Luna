"""
LUNA Calendar Period Log Schemas
================================
Pydantic models for calendar-first period date range creation, editing, and sync.
"""

import uuid
from typing import Optional, List
from datetime import date, datetime
from pydantic import BaseModel, Field, ConfigDict

from backend.app.db.models.period_log import PeriodLog
from backend.app.schemas.cycles import CycleResponse


class PeriodLogCreateRequest(BaseModel):
    """Payload to record a menstrual period date range from the interactive calendar."""
    model_config = ConfigDict(extra="forbid")

    user_id: uuid.UUID = Field(..., description="Authenticated user identity.")
    start_date: date = Field(..., description="First day of bleeding (YYYY-MM-DD).")
    end_date: date = Field(..., description="Last day of bleeding inclusive (YYYY-MM-DD).")
    notes: Optional[str] = Field(default=None, max_length=300, description="Optional personal note.")


class PeriodLogUpdateRequest(BaseModel):
    """Payload to update an existing period date range from the interactive calendar."""
    model_config = ConfigDict(extra="forbid")

    start_date: Optional[date] = Field(default=None, description="Updated first day of bleeding.")
    end_date: Optional[date] = Field(default=None, description="Updated last day of bleeding.")
    notes: Optional[str] = Field(default=None, max_length=300, description="Optional personal note.")


class PeriodLogResponse(BaseModel):
    """Persisted calendar period date range."""
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    start_date: date
    end_date: date
    menses_length: int
    completed_cycle_id: Optional[uuid.UUID] = None
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_db_record(cls, record: PeriodLog) -> "PeriodLogResponse":
        duration = (record.end_date - record.start_date).days + 1
        return cls(
            id=record.id,
            user_id=record.user_id,
            start_date=record.start_date,
            end_date=record.end_date,
            menses_length=duration,
            completed_cycle_id=record.completed_cycle_id,
            notes=record.notes,
            created_at=record.created_at,
            updated_at=record.updated_at,
        )


class PeriodSyncResponse(BaseModel):
    """Combined response returning updated calendar periods and synchronized completed cycles."""
    periods: List[PeriodLogResponse]
    cycles: List[CycleResponse]
    cycles_changed: bool = False
