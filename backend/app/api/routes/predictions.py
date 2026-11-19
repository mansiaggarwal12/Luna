"""
LUNA Prediction Route
=====================
Prediction and feedback endpoints exposing the frozen LUNA ML inference layer and persistence.
Delegates directly to prediction_service and feedback_service and contains zero ML formulas or calibration parameters.
"""

import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.db.database import get_db
from backend.app.db.models.user import User
from backend.app.schemas.predictions import PredictionRequest, PredictionResponse
from backend.app.schemas.feedback import PredictionFeedbackCreateRequest, PredictionFeedbackResponse
from backend.app.services.prediction_service import (
    generate_cycle_prediction,
    get_user_predictions,
    get_single_prediction,
)
from backend.app.services.feedback_service import (
    record_prediction_feedback,
    get_prediction_feedback,
    get_user_feedbacks,
)
from backend.app.api.deps import get_current_user, get_optional_current_user

router = APIRouter(prefix="/predictions", tags=["Predictions"])


@router.post(
    "",
    response_model=PredictionResponse,
    status_code=status.HTTP_200_OK,
    summary="Generate Cycle & Ovulation Prediction",
    description=(
        "Generate point estimates and calibrated prediction intervals for next-cycle length "
        "and estimated ovulation day (EDO) using frozen LUNA research models (Experiments 00–10). "
        "For authenticated users, completed cycles are loaded from PostgreSQL, prediction is generated, "
        "and the result is persisted under the authenticated user identity. Predictions represent statistical "
        "estimates for personal tracking only and do not constitute medical diagnosis, pregnancy prediction, or contraception."
    ),
)
def create_prediction(
    request: PredictionRequest,
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
) -> PredictionResponse:
    """Generate next-cycle and ovulation predictions from history or database records."""
    # If user-backed persistence is requested or Bearer token is provided
    if request.user_id is not None or current_user is not None:
        if current_user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required for user-persisted predictions.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        # Cross-user authorization check: reject if client attempts to run for another user
        if request.user_id is not None and request.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: cannot generate predictions for another user.",
            )

        # Enforce authenticated identity as the persistence owner
        request.user_id = current_user.id
        return generate_cycle_prediction(request, db=db)

    # Stateless in-memory prediction without persistence
    return generate_cycle_prediction(request, db=None)


# ──────────────────────────────────────────────────────────────────────────────
# Feedback Endpoints (defined before dynamic multi-segment /{user_id}/{prediction_id})
# ──────────────────────────────────────────────────────────────────────────────
@router.post(
    "/{prediction_id}/feedback",
    response_model=PredictionFeedbackResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record Prediction Actual Outcome Feedback",
    description=(
        "Record the actual observed cycle length and optional ovulation day against a saved prediction. "
        "Calculates prediction errors and conformal interval inclusion. "
        "Enforces authenticated user ownership and prevents duplicate feedback records."
    ),
)
def submit_feedback(
    prediction_id: uuid.UUID,
    request: PredictionFeedbackCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PredictionFeedbackResponse:
    """Record observed outcome and compute prediction evaluation metrics."""
    feedback = record_prediction_feedback(
        db=db,
        current_user_id=current_user.id,
        prediction_id=prediction_id,
        request=request,
    )
    return PredictionFeedbackResponse.from_db_record(feedback)


@router.get(
    "/{prediction_id}/feedback",
    response_model=PredictionFeedbackResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve Feedback for Prediction",
    description=(
        "Retrieve the recorded actual outcome and error evaluation for a specific prediction. "
        "Enforces authenticated user ownership."
    ),
)
def get_feedback(
    prediction_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PredictionFeedbackResponse:
    """Retrieve evaluation feedback for a saved prediction."""
    feedback = get_prediction_feedback(
        db=db,
        current_user_id=current_user.id,
        prediction_id=prediction_id,
    )
    return PredictionFeedbackResponse.from_db_record(feedback)


@router.get(
    "/{user_id}/feedbacks/all",
    response_model=List[PredictionFeedbackResponse],
    status_code=status.HTTP_200_OK,
    summary="Retrieve User Feedback History",
    description=(
        "Retrieve all evaluation feedback records for the authenticated user, ordered newest first."
    ),
)
def get_user_feedback_history(
    user_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[PredictionFeedbackResponse]:
    """Retrieve historical evaluation feedback for the authenticated user."""
    if user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: cannot access another user's feedback history.",
        )
    feedbacks = get_user_feedbacks(db=db, current_user_id=current_user.id)
    return [PredictionFeedbackResponse.from_db_record(f) for f in feedbacks]


# ──────────────────────────────────────────────────────────────────────────────
# Prediction Retrieval Endpoints
# ──────────────────────────────────────────────────────────────────────────────
@router.get(
    "/{user_id}",
    response_model=List[PredictionResponse],
    status_code=status.HTTP_200_OK,
    summary="Retrieve User Prediction History",
    description=(
        "Retrieve historical predictions generated for the authenticated user, ordered newest first. "
        "Returns persisted database records directly without re-calculating inference."
    ),
)
def get_predictions(
    user_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[PredictionResponse]:
    """Retrieve historical predictions for the authenticated user."""
    # Cross-user authorization validation: reject if client attempts to read another user's predictions
    if user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: cannot access another user's predictions.",
        )

    return get_user_predictions(db, current_user.id)


@router.get(
    "/{user_id}/{prediction_id}",
    response_model=PredictionResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve Single Prediction Record",
    description=(
        "Retrieve a specific persisted prediction record by ID for the authenticated user. "
        "Enforces user ownership scoping to prevent cross-user data exposure. "
        "Returns persisted values without re-running inference."
    ),
)
def get_prediction_by_id(
    user_id: uuid.UUID,
    prediction_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PredictionResponse:
    """Retrieve a single persisted prediction by ID for the authenticated user."""
    # Cross-user authorization validation: reject if client attempts to read another user's prediction
    if user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: cannot access another user's predictions.",
        )

    return get_single_prediction(db, current_user.id, prediction_id)
