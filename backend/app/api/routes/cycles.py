"""
LUNA Cycles API Route
=====================
REST endpoints for logging and retrieving completed historical menstrual cycles.
"""

import uuid
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.db.database import get_db
from backend.app.db.models.user import User
from backend.app.schemas.cycles import CycleCreateRequest, CycleResponse
from backend.app.services.cycle_service import create_cycle, get_user_cycles
from backend.app.api.deps import get_current_user

router = APIRouter(prefix="/cycles", tags=["Cycles"])


@router.post(
    "",
    response_model=CycleResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Log Completed Cycle Observation",
    description=(
        "Persist a completed menstrual cycle observation belonging to the authenticated user. "
        "Enforces application-level data-quality bounds (14.0d - 70.0d cycle length) "
        "and duplicate cycle number prevention."
    ),
)
def post_cycle(
    request: CycleCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CycleResponse:
    """Create and persist a new completed cycle observation for the authenticated user."""
    # Cross-user authorization validation: reject if client attempts to write for another user
    if request.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: cannot create cycles for another user.",
        )

    cycle = create_cycle(db, request)
    return CycleResponse.from_db_record(cycle)


@router.get(
    "/{user_id}",
    response_model=List[CycleResponse],
    status_code=status.HTTP_200_OK,
    summary="Retrieve User Completed Cycles",
    description=(
        "Retrieve all completed cycle observations for the authenticated user sorted in strict "
        "chronological order by cycle_number."
    ),
)
def get_cycles(
    user_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[CycleResponse]:
    """Retrieve chronological cycle observations for the authenticated user."""
    # Cross-user authorization validation: reject if client attempts to read another user's cycles
    if user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: cannot access another user's cycles.",
        )

    cycles = get_user_cycles(db, current_user.id)
    return [CycleResponse.from_db_record(c) for c in cycles]

