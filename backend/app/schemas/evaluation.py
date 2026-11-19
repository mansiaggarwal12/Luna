"""
LUNA Evaluation & Performance Schemas
=====================================
Request and response schemas for retrospective model evaluation,
error aggregation, empirical interval coverage, and subgroup analysis.
"""

import uuid
from typing import List, Optional
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class EvaluationSummaryResponse(BaseModel):
    """Overall counts distinguishing generated predictions from actual evaluated outcomes."""
    model_config = ConfigDict(from_attributes=True)

    total_predictions: int = Field(..., description="Total predictions generated and persisted for the user.")
    evaluated_predictions: int = Field(..., description="Predictions that have at least one actual outcome record.")
    cycle_evaluated_count: int = Field(..., description="Number of evaluations containing valid actual cycle lengths.")
    ovulation_evaluated_count: int = Field(..., description="Number of evaluations containing observed actual ovulation days.")


class MetricGroupResponse(BaseModel):
    """Descriptive accuracy and calibration metrics for a single predicted variable."""
    model_config = ConfigDict(from_attributes=True)

    evaluated_count: int = Field(..., description="Sample count of evaluations used for this metric group.")
    mae: Optional[float] = Field(default=None, description="Mean Absolute Error in days.")
    rmse: Optional[float] = Field(default=None, description="Root Mean Squared Error in days.")
    mean_signed_error: Optional[float] = Field(default=None, description="Mean directional error (actual - predicted) in days.")
    median_absolute_error: Optional[float] = Field(default=None, description="Median Absolute Error in days.")
    empirical_coverage: Optional[float] = Field(default=None, description="Fraction of actual outcomes inside prediction intervals [0.0 - 1.0].")
    mean_interval_width: Optional[float] = Field(default=None, description="Mean width of prediction intervals in days.")
    median_interval_width: Optional[float] = Field(default=None, description="Median width of prediction intervals in days.")


class ConfidenceCoverageResponse(BaseModel):
    """Empirical interval coverage grouped by nominal calibrated confidence level."""
    model_config = ConfigDict(from_attributes=True)

    confidence_level: float = Field(..., description="Nominal confidence level (e.g. 0.80, 0.90, 0.95).")
    evaluated_count: int = Field(..., description="Number of evaluated predictions generated at this nominal level.")
    empirical_coverage: float = Field(..., description="Empirically observed inclusion fraction.")
    mean_interval_width: float = Field(..., description="Mean prediction interval width at this confidence level.")


class SubgroupMetricResponse(BaseModel):
    """Descriptive metrics stratified by tracking history maturity tier."""
    model_config = ConfigDict(from_attributes=True)

    subgroup_name: str = Field(..., description="Maturity tier or strata label (e.g. 't=1', 't>=4').")
    sample_size: int = Field(..., description="Number of evaluated observations in this subgroup.")
    mae: Optional[float] = Field(default=None, description="Mean Absolute Error in days for this subgroup.")
    empirical_coverage: Optional[float] = Field(default=None, description="Empirical interval coverage for this subgroup.")
    is_small_sample: bool = Field(..., description="True if sample size is below the reliability threshold (< 3).")


class EvaluatedDataPoint(BaseModel):
    """Single paired prediction and observed outcome record for visualization."""
    model_config = ConfigDict(from_attributes=True)

    prediction_id: uuid.UUID = Field(..., description="Persisted prediction identifier.")
    prediction_timestamp: datetime = Field(..., description="Timestamp when prediction was generated.")
    predicted_cycle_length: float = Field(..., description="Point estimate for cycle length in days.")
    actual_cycle_length: float = Field(..., description="Actual observed cycle length in days.")
    cycle_error: float = Field(..., description="Signed error (actual - predicted) in days.")
    cycle_absolute_error: float = Field(..., description="Absolute error in days.")
    cycle_in_interval: bool = Field(..., description="True if actual cycle length fell inside interval.")
    predicted_ovulation_day: Optional[float] = Field(default=None, description="Point estimate for ovulation day, if available.")
    actual_ovulation_day: Optional[float] = Field(default=None, description="Actual observed ovulation day, if logged.")
    ovulation_error: Optional[float] = Field(default=None, description="Signed ovulation error, if logged.")
    ovulation_absolute_error: Optional[float] = Field(default=None, description="Absolute ovulation error, if logged.")
    ovulation_in_interval: Optional[bool] = Field(default=None, description="True if actual ovulation fell inside interval.")


class EvaluationDashboardResponse(BaseModel):
    """Comprehensive evaluation payload for authenticated user's performance dashboard."""
    model_config = ConfigDict(from_attributes=True)

    user_id: uuid.UUID = Field(..., description="Authenticated user identifier.")
    summary: EvaluationSummaryResponse
    cycle_metrics: MetricGroupResponse
    ovulation_metrics: MetricGroupResponse
    confidence_coverage: List[ConfidenceCoverageResponse]
    subgroups: List[SubgroupMetricResponse]
    data_points: List[EvaluatedDataPoint]
