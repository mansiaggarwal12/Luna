"""
LUNA Prediction Feedback Service
================================
Domain service handling retrospective outcome feedback, error calculations,
and interval coverage tracking.

Scope Notice:
This service handles observational evaluation tracking for past predictions.
It does NOT perform automatic model retraining, online learning, or dynamic recalibration.
"""

import uuid
from typing import List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import select

from backend.app.db.models.prediction import Prediction
from backend.app.db.models.prediction_feedback import PredictionFeedback
from backend.app.db.models.cycle import Cycle
from backend.app.schemas.feedback import PredictionFeedbackCreateRequest
from backend.app.services.exceptions import (
    PredictionNotFoundError,
    DuplicateFeedbackError,
    FeedbackNotFoundError,
    OwnershipError,
)


def record_prediction_feedback(
    db: Session,
    current_user_id: uuid.UUID,
    prediction_id: uuid.UUID,
    request: PredictionFeedbackCreateRequest,
) -> PredictionFeedback:
    """
    Record observed completed cycle outcome against an existing persisted prediction.
    Calculates signed error, absolute error, and empirical interval inclusion on the backend.
    Enforces user ownership and duplicate submission prevention.
    """
    prediction = db.get(Prediction, prediction_id)
    if prediction is None:
        raise PredictionNotFoundError(f"Prediction {prediction_id} not found.")

    # Ownership enforcement: authenticated user must own the prediction
    if prediction.user_id != current_user_id:
        raise OwnershipError("Access denied: cannot record feedback for another user's prediction.")

    # Duplicate feedback prevention: exactly one feedback record per prediction
    stmt = select(PredictionFeedback).where(PredictionFeedback.prediction_id == prediction_id)
    existing_feedback = db.execute(stmt).scalars().first()
    if existing_feedback is not None:
        raise DuplicateFeedbackError("Feedback has already been recorded for this prediction.")

    # Optional cycle reference validation
    if request.actual_cycle_id is not None:
        referenced_cycle = db.get(Cycle, request.actual_cycle_id)
        if referenced_cycle is not None and referenced_cycle.user_id != current_user_id:
            raise OwnershipError("Access denied: referenced cycle belongs to another user.")

    # Mathematical error calculation (performed authoritatively on backend)
    # cycle_length_error = actual_cycle_length - predicted_point
    cycle_length_error = round(float(request.actual_cycle_length) - float(prediction.cycle_point), 4)
    cycle_absolute_error = round(abs(cycle_length_error), 4)
    cycle_interval_contains_actual = bool(
        prediction.cycle_lower <= request.actual_cycle_length <= prediction.cycle_upper
    )

    ovulation_day_error: Optional[float] = None
    ovulation_absolute_error: Optional[float] = None
    ovulation_interval_contains_actual: Optional[bool] = None

    if request.actual_ovulation_day is not None:
        ovulation_day_error = round(float(request.actual_ovulation_day) - float(prediction.ovulation_point), 4)
        ovulation_absolute_error = round(abs(ovulation_day_error), 4)
        ovulation_interval_contains_actual = bool(
            prediction.ovulation_lower <= request.actual_ovulation_day <= prediction.ovulation_upper
        )

    metadata_json = {
        "cycle_absolute_error": cycle_absolute_error,
        "cycle_interval_contains_actual": cycle_interval_contains_actual,
        "ovulation_absolute_error": ovulation_absolute_error,
        "ovulation_interval_contains_actual": ovulation_interval_contains_actual,
    }

    feedback = PredictionFeedback(
        id=uuid.uuid4(),
        prediction_id=prediction.id,
        actual_cycle_id=request.actual_cycle_id,
        actual_cycle_length=request.actual_cycle_length,
        actual_ovulation_day=request.actual_ovulation_day,
        cycle_length_error=cycle_length_error,
        ovulation_day_error=ovulation_day_error,
        notes=request.notes,
        metadata_json=metadata_json,
    )

    db.add(feedback)
    db.commit()
    db.refresh(feedback)
    return feedback


def get_prediction_feedback(
    db: Session,
    current_user_id: uuid.UUID,
    prediction_id: uuid.UUID,
) -> PredictionFeedback:
    """
    Retrieve feedback observation for a specific prediction.
    Enforces user ownership.
    """
    prediction = db.get(Prediction, prediction_id)
    if prediction is None:
        raise PredictionNotFoundError(f"Prediction {prediction_id} not found.")

    if prediction.user_id != current_user_id:
        raise OwnershipError("Access denied: cannot access another user's prediction feedback.")

    stmt = select(PredictionFeedback).where(PredictionFeedback.prediction_id == prediction_id)
    feedback = db.execute(stmt).scalars().first()
    if feedback is None:
        raise FeedbackNotFoundError("No feedback recorded for this prediction.")

    return feedback


def get_user_feedbacks(
    db: Session,
    current_user_id: uuid.UUID,
) -> List[PredictionFeedback]:
    """
    Retrieve all feedback observations recorded for the authenticated user, ordered newest first.
    """
    stmt = (
        select(PredictionFeedback)
        .join(Prediction, PredictionFeedback.prediction_id == Prediction.id)
        .where(Prediction.user_id == current_user_id)
        .order_by(PredictionFeedback.feedback_timestamp.desc())
    )
    return list(db.execute(stmt).scalars().all())
