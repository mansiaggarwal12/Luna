"""
LUNA Prediction Feedback Schemas
================================
Request and response models for retrospective actual-outcome feedback
and statistical error tracking.
"""

import uuid
from typing import Optional
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict, model_validator

from backend.app.db.models.prediction_feedback import PredictionFeedback


class PredictionFeedbackCreateRequest(BaseModel):
    """
    Request payload for recording an observed completed cycle outcome against a saved prediction.
    """
    model_config = ConfigDict(extra="forbid")

    actual_cycle_id: Optional[uuid.UUID] = Field(
        default=None,
        description="Optional referenced cycle observation UUID.",
    )
    actual_cycle_length: float = Field(
        ...,
        ge=14.0,
        le=70.0,
        description="Actual completed cycle length in days (supported bounds: 14.0d - 70.0d).",
        examples=[28.0],
    )
    actual_ovulation_day: Optional[float] = Field(
        default=None,
        ge=5.0,
        description="Actual estimated ovulation day from cycle onset, if observed.",
        examples=[14.0],
    )
    notes: Optional[str] = Field(
        default=None,
        description="Optional personal tracking notes regarding this observation.",
    )

    @model_validator(mode="after")
    def validate_phase_consistency(self) -> "PredictionFeedbackCreateRequest":
        if self.actual_ovulation_day is not None:
            if self.actual_ovulation_day >= self.actual_cycle_length:
                raise ValueError("Observed ovulation day must be strictly less than actual cycle length.")
            if self.actual_cycle_length - self.actual_ovulation_day < 1.0:
                raise ValueError("Observed ovulation day must precede cycle end by at least 1.0 day.")
        return self


class PredictionFeedbackResponse(BaseModel):
    """
    Response model exposing actual observed outcome, prediction errors, and interval inclusion.
    """
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID = Field(..., description="Unique feedback observation identifier.")
    prediction_id: uuid.UUID = Field(..., description="Referenced prediction identifier.")
    actual_cycle_id: Optional[uuid.UUID] = Field(default=None, description="Linked cycle observation identifier.")
    feedback_timestamp: datetime = Field(..., description="Timestamp of feedback submission.")
    actual_cycle_length: float = Field(..., description="Actual observed cycle length in days.")
    actual_ovulation_day: Optional[float] = Field(default=None, description="Actual observed ovulation day, if logged.")
    cycle_length_error: float = Field(..., description="Signed error: actual_cycle_length - predicted_point.")
    cycle_absolute_error: float = Field(..., description="Absolute error: abs(actual_cycle_length - predicted_point).")
    cycle_interval_contains_actual: bool = Field(..., description="True if actual cycle length falls inside prediction interval.")
    ovulation_day_error: Optional[float] = Field(default=None, description="Signed error: actual_ovulation_day - predicted_point.")
    ovulation_absolute_error: Optional[float] = Field(default=None, description="Absolute error: abs(actual_ovulation_day - predicted_point).")
    ovulation_interval_contains_actual: Optional[bool] = Field(default=None, description="True if actual ovulation falls inside interval.")
    notes: Optional[str] = Field(default=None, description="Observation notes.")
    created_at: datetime = Field(..., description="Timestamp of record creation.")

    @classmethod
    def from_db_record(cls, record: PredictionFeedback) -> "PredictionFeedbackResponse":
        meta = record.metadata_json or {}
        cycle_abs_err = meta.get("cycle_absolute_error", abs(record.cycle_length_error) if record.cycle_length_error is not None else 0.0)
        cycle_in_int = meta.get("cycle_interval_contains_actual", False)
        ov_abs_err = meta.get("ovulation_absolute_error")
        if ov_abs_err is None and record.ovulation_day_error is not None:
            ov_abs_err = abs(record.ovulation_day_error)
        ov_in_int = meta.get("ovulation_interval_contains_actual")

        return cls(
            id=record.id,
            prediction_id=record.prediction_id,
            actual_cycle_id=record.actual_cycle_id,
            feedback_timestamp=record.feedback_timestamp,
            actual_cycle_length=record.actual_cycle_length if record.actual_cycle_length is not None else 0.0,
            actual_ovulation_day=record.actual_ovulation_day,
            cycle_length_error=record.cycle_length_error if record.cycle_length_error is not None else 0.0,
            cycle_absolute_error=float(cycle_abs_err),
            cycle_interval_contains_actual=bool(cycle_in_int),
            ovulation_day_error=record.ovulation_day_error,
            ovulation_absolute_error=float(ov_abs_err) if ov_abs_err is not None else None,
            ovulation_interval_contains_actual=bool(ov_in_int) if ov_in_int is not None else None,
            notes=record.notes,
            created_at=record.created_at,
        )
