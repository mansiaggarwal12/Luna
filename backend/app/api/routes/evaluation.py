"""
LUNA Evaluation Route
=====================
Exposes read-only statistical evaluation analytics over persisted predictions and feedback.
Enforces authenticated user ownership. Does NOT call inference or modify database records.
"""

import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.db.database import get_db
from backend.app.db.models.user import User
from backend.app.schemas.evaluation import EvaluationDashboardResponse
from backend.app.services.evaluation_service import get_user_evaluation_metrics
from backend.app.api.deps import get_current_user

router = APIRouter(prefix="/evaluation", tags=["Evaluation"])


@router.get(
    "/{user_id}",
    response_model=EvaluationDashboardResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve User Evaluation Dashboard",
    description=(
        "Retrieve aggregated performance and calibration metrics (MAE, RMSE, directional bias, "
        "empirical interval coverage, and subgroup analysis) for historical predictions with recorded actual outcomes. "
        "Read-only query executing zero ML inference and zero database mutations."
    ),
)
def get_evaluation(
    user_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EvaluationDashboardResponse:
    """Retrieve statistical evaluation metrics for the authenticated user."""
    # Cross-user authorization validation: reject if client attempts to read another user's evaluation
    if user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: cannot access another user's evaluation dashboard.",
        )

    return get_user_evaluation_metrics(db=db, current_user_id=current_user.id)
