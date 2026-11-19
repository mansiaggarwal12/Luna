"""
LUNA Prediction Schemas
=======================
Pydantic schemas for the LUNA ML inference endpoint.
Defines input validation contracts and structured output payloads.
"""

import uuid
from typing import List, Optional, Literal, Dict, Any
from pydantic import BaseModel, Field, ConfigDict

from ml.schemas import CycleRecord, UserCycleHistory, PredictionResult
from backend.app.db.models.prediction import Prediction
from backend.app.schemas.feedback import PredictionFeedbackResponse


class CycleInput(BaseModel):
    """
    Completed historical cycle observation preceding the prediction cycle.
    """
    model_config = ConfigDict(extra="forbid")

    cycle_number: int = Field(
        ...,
        description="Sequential 1-based index of the completed cycle.",
        examples=[1],
    )
    cycle_length: float = Field(
        ...,
        description="Total duration of the completed cycle in days.",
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
    start_date: Optional[str] = Field(
        default=None,
        description="Optional ISO date string for cycle onset (YYYY-MM-DD).",
        examples=["2026-01-01"],
    )

    def to_ml_record(self) -> CycleRecord:
        """Convert API model to frozen ML domain CycleRecord."""
        return CycleRecord(
            cycle_number=self.cycle_number,
            cycle_length=self.cycle_length,
            ovulation_day=self.ovulation_day,
            menses_length=self.menses_length,
            start_date=self.start_date,
        )


class PredictionRequest(BaseModel):
    """
    Prediction request payload containing completed historical cycles and desired coverage.
    """
    model_config = ConfigDict(extra="forbid")

    user_id: Optional[uuid.UUID] = Field(
        default=None,
        description="Optional user ID. When provided, historical cycles are loaded from PostgreSQL and prediction is persisted.",
        examples=["38cc2635-5e95-4a6b-871f-f102f865cf2e"],
    )
    cycles: Optional[List[CycleInput]] = Field(
        default=None,
        description="Chronological list of completed past cycles for stateless calls when user_id is omitted.",
    )
    confidence_level: Literal[0.80, 0.90, 0.95] = Field(
        default=0.90,
        description=(
            "Confidence level requested/associated with the frozen calibrated interval "
            "(empirically evaluated under participant-grouped validation; not an individual coverage guarantee)."
        ),
        examples=[0.90],
    )

    def to_ml_history(self) -> UserCycleHistory:
        """Convert API request cycles to frozen ML domain UserCycleHistory."""
        cycle_records = [c.to_ml_record() for c in (self.cycles or [])]
        return UserCycleHistory(cycles=cycle_records)


class CyclePredictionResponse(BaseModel):
    """
    Cycle-length point prediction and calibrated prediction interval.
    """
    point: float = Field(..., description="Point estimate for next-cycle length in days.")
    lower: float = Field(..., description="Lower bound of conformal prediction interval.")
    upper: float = Field(..., description="Upper bound of conformal prediction interval.")
    width: float = Field(..., description="Total interval width in days.")
    confidence_level: float = Field(
        ...,
        description="Confidence level associated with the frozen calibrated interval (not an individual or clinical coverage guarantee).",
    )
    maturity_tier: str = Field(..., description="Maturity stratification tier (e.g. 't=1', 't>=4').")
    model_version: str = Field(..., description="Validated point model architecture identifier.")
    calibration_version: str = Field(..., description="Validated conformal calibration identifier.")


class OvulationPredictionResponse(BaseModel):
    """
    Estimated Ovulation Day (EDO) point prediction and calibrated prediction interval.
    """
    point: float = Field(..., description="Point estimate for next estimated ovulation day.")
    lower: float = Field(..., description="Lower bound of conformal prediction interval.")
    upper: float = Field(..., description="Upper bound of conformal prediction interval.")
    width: float = Field(..., description="Total interval width in days.")
    confidence_level: float = Field(
        ...,
        description="Confidence level associated with the frozen calibrated interval (not an individual or clinical coverage guarantee).",
    )
    is_fallback: bool = Field(..., description="True if point estimate fell back to population center.")
    maturity_tier: str = Field(..., description="Maturity stratification tier.")
    model_version: str = Field(..., description="Validated point model architecture identifier.")
    calibration_version: str = Field(..., description="Validated conformal calibration identifier.")


class JointPredictionResponse(BaseModel):
    """
    Joint phase prediction region with phase-coherence constraint.
    """
    cycle_lower: float = Field(..., description="Lower bound of joint cycle-length region.")
    cycle_upper: float = Field(..., description="Upper bound of joint cycle-length region.")
    ovulation_lower: float = Field(..., description="Lower bound of joint EDO region.")
    ovulation_upper: float = Field(..., description="Upper bound of joint EDO region.")
    area: float = Field(..., description="Joint rectangular/clipped region area in square days.")
    min_implied_luteal: float = Field(..., description="Minimum implied luteal duration in region.")
    coherence_constraint_applied: bool = Field(..., description="True if 09C phase clipping was applied.")
    confidence_level: float = Field(
        ...,
        description="Confidence level associated with the frozen calibrated joint region (not an individual or clinical coverage guarantee).",
    )
    model_version: str = Field(..., description="Validated joint model architecture identifier.")
    calibration_version: str = Field(..., description="Validated joint calibration identifier.")


class PredictionMetadataResponse(BaseModel):
    """
    Audit provenance, data tracking metadata, and health-safety disclaimer.
    """
    model_version: str = Field(..., description="Composite model version identifier.")
    calibration_version: str = Field(..., description="Composite calibration version identifier.")
    prediction_timestamp: str = Field(..., description="ISO 8601 UTC timestamp of inference execution.")
    maturity_level: str = Field(..., description="Historical tracking maturity tier.")
    history_count: int = Field(..., description="Number of completed cycle records processed.")
    edo_history_count: int = Field(..., description="Number of completed cycles with recorded ovulation.")
    is_cold_start: bool = Field(..., description="True if prediction was generated with zero historical cycles.")
    disclaimer: str = Field(
        ...,
        description="Statistical prediction interval for personal tracking information only. Not intended for diagnostic use, pregnancy prediction, or contraception."
    )


class PredictionResponse(BaseModel):
    """
    Structured response payload for the LUNA ML inference endpoint.
    """
    id: Optional[uuid.UUID] = Field(default=None, description="Persisted prediction ID, if saved.")
    user_id: Optional[uuid.UUID] = Field(default=None, description="Referenced user ID, if persisted.")
    cycle_length: CyclePredictionResponse
    ovulation_day: OvulationPredictionResponse
    joint_prediction: JointPredictionResponse
    metadata: PredictionMetadataResponse
    feedback: Optional[PredictionFeedbackResponse] = Field(
        default=None,
        description="Observed actual outcome feedback and error evaluation, if recorded.",
    )

    @classmethod
    def from_ml_result(
        cls,
        result: PredictionResult,
        user_id: Optional[uuid.UUID] = None,
        prediction_id: Optional[uuid.UUID] = None,
    ) -> "PredictionResponse":
        """Factory constructor mapping frozen ML PredictionResult to API response."""
        return cls(
            id=prediction_id,
            user_id=user_id,
            cycle_length=CyclePredictionResponse(
                point=result.cycle_length.point,
                lower=result.cycle_length.interval.lower,
                upper=result.cycle_length.interval.upper,
                width=result.cycle_length.interval.width,
                confidence_level=result.cycle_length.interval.confidence_level,
                maturity_tier=result.cycle_length.maturity_tier,
                model_version=result.cycle_length.model_version,
                calibration_version=result.cycle_length.calibration_version,
            ),
            ovulation_day=OvulationPredictionResponse(
                point=result.ovulation_day.point,
                lower=result.ovulation_day.interval.lower,
                upper=result.ovulation_day.interval.upper,
                width=result.ovulation_day.interval.width,
                confidence_level=result.ovulation_day.interval.confidence_level,
                is_fallback=result.ovulation_day.is_fallback,
                maturity_tier=result.ovulation_day.maturity_tier,
                model_version=result.ovulation_day.model_version,
                calibration_version=result.ovulation_day.calibration_version,
            ),
            joint_prediction=JointPredictionResponse(
                cycle_lower=result.joint_prediction.cycle_lower,
                cycle_upper=result.joint_prediction.cycle_upper,
                ovulation_lower=result.joint_prediction.ovulation_lower,
                ovulation_upper=result.joint_prediction.ovulation_upper,
                area=result.joint_prediction.area,
                min_implied_luteal=result.joint_prediction.min_implied_luteal,
                coherence_constraint_applied=result.joint_prediction.coherence_constraint_applied,
                confidence_level=result.joint_prediction.confidence_level,
                model_version=result.joint_prediction.model_version,
                calibration_version=result.joint_prediction.calibration_version,
            ),
            metadata=PredictionMetadataResponse(
                model_version=result.metadata.model_version,
                calibration_version=result.metadata.calibration_version,
                prediction_timestamp=result.metadata.prediction_timestamp,
                maturity_level=result.metadata.maturity_level,
                history_count=result.metadata.history_count,
                edo_history_count=result.metadata.edo_history_count,
                is_cold_start=result.metadata.is_cold_start,
                disclaimer=result.metadata.disclaimer,
            ),
        )

    @classmethod
    def from_db_record(cls, record: Prediction) -> "PredictionResponse":
        """Factory constructor mapping persisted SQLAlchemy Prediction instance to API response."""
        return cls(
            id=record.id,
            user_id=record.user_id,
            cycle_length=CyclePredictionResponse(
                point=record.cycle_point,
                lower=record.cycle_lower,
                upper=record.cycle_upper,
                width=record.cycle_width,
                confidence_level=record.cycle_confidence_level,
                maturity_tier=record.cycle_maturity_tier,
                model_version=record.model_version.split("+")[0] if "+" in record.model_version else record.model_version,
                calibration_version=record.calibration_version.split("+")[0] if "+" in record.calibration_version else record.calibration_version,
            ),
            ovulation_day=OvulationPredictionResponse(
                point=record.ovulation_point,
                lower=record.ovulation_lower,
                upper=record.ovulation_upper,
                width=record.ovulation_width,
                confidence_level=record.ovulation_confidence_level,
                is_fallback=record.ovulation_is_fallback,
                maturity_tier=record.ovulation_maturity_tier,
                model_version=record.model_version.split("+")[1] if "+" in record.model_version else record.model_version,
                calibration_version=record.calibration_version.split("+")[1] if "+" in record.calibration_version else record.calibration_version,
            ),
            joint_prediction=JointPredictionResponse(
                cycle_lower=record.joint_cycle_lower,
                cycle_upper=record.joint_cycle_upper,
                ovulation_lower=record.joint_ovulation_lower,
                ovulation_upper=record.joint_ovulation_upper,
                area=record.joint_area,
                min_implied_luteal=record.joint_min_implied_luteal,
                coherence_constraint_applied=record.coherence_constraint_applied,
                confidence_level=record.joint_confidence_level,
                model_version="luna-joint-conformal-09B",
                calibration_version="luna-coherence-constrained-09C",
            ),
            metadata=PredictionMetadataResponse(
                model_version=record.model_version,
                calibration_version=record.calibration_version,
                prediction_timestamp=record.prediction_timestamp.isoformat(),
                maturity_level=record.cycle_maturity_tier,
                history_count=record.history_count,
                edo_history_count=record.edo_history_count,
                is_cold_start=record.is_cold_start,
                disclaimer=record.disclaimer,
            ),
            feedback=(
                PredictionFeedbackResponse.from_db_record(record.feedbacks[-1])
                if record.feedbacks
                else None
            ),
        )
