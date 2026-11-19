"""
LUNA Production ML Inference Schemas
====================================
Typed data structures for historical cycle observations, prediction inputs,
point estimates, calibrated statistical prediction intervals, and provenance metadata.

These structures enforce strict type safety and separate central statistical predictions
from empirically calibrated prediction intervals without making clinical guarantees.
"""

from dataclasses import dataclass, field
from typing import List, Optional
from datetime import datetime


@dataclass(frozen=True)
class CycleRecord:
    """
    A single completed historical cycle record available before the target cycle begins.
    
    Attributes:
        cycle_number: Sequential index of the completed cycle (1-based).
        cycle_length: Total duration of the completed cycle in days.
        ovulation_day: Estimated day of ovulation (EDO) if detected/monitored, in days from cycle onset.
        menses_length: Duration of menses bleeding in days, if logged.
        start_date: Optional ISO date string of cycle onset for logging/auditing.
    """
    cycle_number: int
    cycle_length: float
    ovulation_day: Optional[float] = None
    menses_length: Optional[float] = None
    start_date: Optional[str] = None


@dataclass(frozen=True)
class UserCycleHistory:
    """
    Longitudinal collection of completed historical cycles for an individual user.
    Only information strictly preceding the target prediction cycle may be included.
    """
    cycles: List[CycleRecord] = field(default_factory=list)
    client_id: Optional[str] = None

    @property
    def history_count(self) -> int:
        return len(self.cycles)

    @property
    def edo_history_count(self) -> int:
        return sum(1 for c in self.cycles if c.ovulation_day is not None)


@dataclass(frozen=True)
class IntervalBound:
    """
    Statistical prediction interval calibrated under split conformal prediction.
    
    This represents an empirical range evaluated under participant-grouped cross-validation,
    not an individual certainty or clinical guarantee.
    """
    lower: float
    upper: float
    width: float
    confidence_level: float


@dataclass(frozen=True)
class CyclePrediction:
    """
    Cycle-length point estimate and calibrated prediction interval.
    """
    point: float
    interval: IntervalBound
    maturity_tier: str
    model_version: str
    calibration_version: str


@dataclass(frozen=True)
class OvulationPrediction:
    """
    Estimated Ovulation Day (EDO) point estimate and calibrated prediction interval.
    """
    point: float
    interval: IntervalBound
    is_fallback: bool
    maturity_tier: str
    model_version: str
    calibration_version: str


@dataclass(frozen=True)
class JointPrediction:
    """
    Joint phase prediction region for cycle length and EDO.
    Preserves distinction between 09B rectangular region and 09C coherence constraint.
    """
    cycle_lower: float
    cycle_upper: float
    ovulation_lower: float
    ovulation_upper: float
    area: float
    min_implied_luteal: float
    coherence_constraint_applied: bool
    confidence_level: float
    model_version: str
    calibration_version: str


@dataclass(frozen=True)
class PredictionMetadata:
    """
    Auditable provenance and execution metadata for a generated prediction.
    """
    model_version: str
    calibration_version: str
    prediction_timestamp: str
    maturity_level: str
    history_count: int
    edo_history_count: int
    is_cold_start: bool
    disclaimer: str = (
        "Statistical prediction interval for personal tracking information only. "
        "Not intended for diagnostic use, pregnancy prediction, or contraception."
    )


@dataclass(frozen=True)
class PredictionResult:
    """
    Unified production prediction payload.
    Exposes clean cycle, ovulation, joint regions, and metadata.
    """
    cycle_length: CyclePrediction
    ovulation_day: OvulationPrediction
    joint_prediction: JointPrediction
    metadata: PredictionMetadata
