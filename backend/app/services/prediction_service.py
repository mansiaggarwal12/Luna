"""
LUNA Prediction Service
=======================
Handles prediction generation, persistence to PostgreSQL, and history retrieval.
Connects database-persisted cycle histories to the frozen ML inference layer.
"""

import uuid
from typing import List, Optional
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.db.models.user import User
from backend.app.db.models.cycle import Cycle
from backend.app.db.models.prediction import Prediction
from backend.app.schemas.predictions import PredictionRequest, PredictionResponse
from backend.app.services.exceptions import UserNotFoundError, PredictionNotFoundError
from ml.schemas import CycleRecord, UserCycleHistory
from ml.inference import generate_prediction


def generate_cycle_prediction(
    request: PredictionRequest,
    db: Optional[Session] = None,
) -> PredictionResponse:
    """
    Generate next-cycle and ovulation prediction.
    If request.user_id is provided, loads historical cycles from PostgreSQL, runs
    inference, persists the resulting Prediction record, and returns the persisted response.
    If request.user_id is None, runs stateless in-memory inference.

    Args:
        request: Validated API PredictionRequest model.
        db: Optional database session (required if user_id is provided).

    Returns:
        PredictionResponse populated from ML inference result or persisted record.
    """
    # ── CASE A: Database-backed user prediction ──────────────────────────────
    if request.user_id is not None:
        if db is None:
            raise ValueError("Database session is required for user-backed predictions.")

        # 1. Verify user exists
        user = db.get(User, request.user_id)
        if not user:
            raise UserNotFoundError(f"User with ID '{request.user_id}' not found.")

        # 2. Retrieve user's completed cycles in strict chronological order
        stmt = (
            select(Cycle)
            .where(Cycle.user_id == request.user_id)
            .order_by(Cycle.cycle_number.asc())
        )
        db_cycles = list(db.scalars(stmt).all())

        # 3. Convert DB records to frozen ML UserCycleHistory contract
        ml_records = [
            CycleRecord(
                cycle_number=c.cycle_number,
                cycle_length=c.cycle_length,
                ovulation_day=c.ovulation_day,
                menses_length=c.menses_length,
                start_date=c.start_date.isoformat() if c.start_date else None,
            )
            for c in db_cycles
        ]
        history = UserCycleHistory(cycles=ml_records, client_id=str(request.user_id))

        # 4. Generate prediction via frozen ML inference layer
        ml_result = generate_prediction(
            history=history,
            confidence_level=request.confidence_level,
        )

        # 5. Persist Prediction ORM record with transaction safety
        pred_record = Prediction(
            user_id=request.user_id,
            prediction_timestamp=datetime.now(timezone.utc),
            cycle_point=ml_result.cycle_length.point,
            cycle_lower=ml_result.cycle_length.interval.lower,
            cycle_upper=ml_result.cycle_length.interval.upper,
            cycle_width=ml_result.cycle_length.interval.width,
            cycle_confidence_level=ml_result.cycle_length.interval.confidence_level,
            cycle_maturity_tier=ml_result.cycle_length.maturity_tier,
            ovulation_point=ml_result.ovulation_day.point,
            ovulation_lower=ml_result.ovulation_day.interval.lower,
            ovulation_upper=ml_result.ovulation_day.interval.upper,
            ovulation_width=ml_result.ovulation_day.interval.width,
            ovulation_confidence_level=ml_result.ovulation_day.interval.confidence_level,
            ovulation_is_fallback=ml_result.ovulation_day.is_fallback,
            ovulation_maturity_tier=ml_result.ovulation_day.maturity_tier,
            joint_cycle_lower=ml_result.joint_prediction.cycle_lower,
            joint_cycle_upper=ml_result.joint_prediction.cycle_upper,
            joint_ovulation_lower=ml_result.joint_prediction.ovulation_lower,
            joint_ovulation_upper=ml_result.joint_prediction.ovulation_upper,
            joint_area=ml_result.joint_prediction.area,
            joint_min_implied_luteal=ml_result.joint_prediction.min_implied_luteal,
            coherence_constraint_applied=ml_result.joint_prediction.coherence_constraint_applied,
            joint_confidence_level=ml_result.joint_prediction.confidence_level,
            model_version=ml_result.metadata.model_version,
            calibration_version=ml_result.metadata.calibration_version,
            history_count=ml_result.metadata.history_count,
            edo_history_count=ml_result.metadata.edo_history_count,
            is_cold_start=ml_result.metadata.is_cold_start,
            disclaimer=ml_result.metadata.disclaimer,
            metadata_json={
                "input_cycle_ids": [str(c.id) for c in db_cycles],
                "input_cycles_count": len(db_cycles),
                "application_version": "v1.0.0",
                "feature_snapshot": {
                    "history_count": ml_result.metadata.history_count,
                    "edo_history_count": ml_result.metadata.edo_history_count,
                    "maturity_tier": ml_result.cycle_length.maturity_tier,
                    "is_cold_start": ml_result.metadata.is_cold_start,
                },
                "provenance": {
                    "application_engine_version": "v1.0.0",
                    "cycle_point_model": "luna-cycle-04BA",
                    "edo_point_model": "luna-edo-histmean-06",
                    "cycle_calibration": "luna-cycle-conformal-05B",
                    "edo_calibration": "luna-edo-conformal-07B",
                    "joint_calibration": "luna-joint-conformal-09B",
                    "coherence_constraint": "luna-coherence-constrained-09C",
                },
            },
        )
        try:
            db.add(pred_record)
            db.commit()
            db.refresh(pred_record)
        except Exception:
            db.rollback()
            raise

        return PredictionResponse.from_db_record(pred_record)

    # ── CASE B: Stateless in-memory prediction ────────────────────────────────
    ml_history = request.to_ml_history()
    ml_result = generate_prediction(
        history=ml_history,
        confidence_level=request.confidence_level,
    )
    return PredictionResponse.from_ml_result(ml_result)


def get_user_predictions(db: Session, user_id: uuid.UUID) -> List[PredictionResponse]:
    """
    Retrieve user's historical prediction records ordered newest first.
    Returns persisted records without re-running inference.
    """
    user = db.get(User, user_id)
    if not user:
        raise UserNotFoundError(f"User with ID '{user_id}' not found.")

    stmt = (
        select(Prediction)
        .where(Prediction.user_id == user_id)
        .order_by(Prediction.created_at.desc())
    )
    predictions = list(db.scalars(stmt).all())
    return [PredictionResponse.from_db_record(p) for p in predictions]


def get_single_prediction(
    db: Session,
    user_id: uuid.UUID,
    prediction_id: uuid.UUID,
) -> PredictionResponse:
    """
    Retrieve a specific persisted prediction record for a user.
    Enforces user scoping to prevent cross-user data leakage.
    Returns persisted record without re-running inference.
    """
    stmt = select(Prediction).where(
        Prediction.id == prediction_id,
        Prediction.user_id == user_id,
    )
    prediction = db.scalars(stmt).first()
    if not prediction:
        raise PredictionNotFoundError(
            f"Prediction with ID '{prediction_id}' not found for user '{user_id}'."
        )
    return PredictionResponse.from_db_record(prediction)
