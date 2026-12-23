"""
LUNA Calendar Periods API Route
===============================
REST endpoints for calendar-first period date logging and cycle synchronization.
"""

import uuid
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.db.database import get_db
from backend.app.db.models.user import User
from backend.app.schemas.cycles import CycleResponse
from backend.app.schemas.periods import (
    PeriodLogCreateRequest,
    PeriodLogUpdateRequest,
    PeriodLogResponse,
    PeriodSyncResponse,
)
from backend.app.services.period_service import (
    get_user_periods,
    create_period_log,
    update_period_log,
    delete_period_log,
)
from backend.app.api.deps import get_current_user

router = APIRouter(prefix="/periods", tags=["Periods"])


@router.get(
    "/{user_id}",
    response_model=List[PeriodLogResponse],
    status_code=status.HTTP_200_OK,
    summary="List Calendar Period Ranges",
)
def get_periods(
    user_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[PeriodLogResponse]:
    """Retrieve all calendar period date ranges belonging to the authenticated user."""
    if user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: cannot access another user's period logs.",
        )

    periods = get_user_periods(db, current_user.id)
    return [PeriodLogResponse.from_db_record(p) for p in periods]


@router.post(
    "",
    response_model=PeriodSyncResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record Period Range from Calendar",
)
def post_period(
    request: PeriodLogCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PeriodSyncResponse:
    """Persist a calendar period date range and synchronize completed cycles."""
    if request.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: cannot create period logs for another user.",
        )

    periods, cycles, cycles_changed = create_period_log(db, current_user.id, request)
    return PeriodSyncResponse(
        periods=[PeriodLogResponse.from_db_record(p) for p in periods],
        cycles=[CycleResponse.from_db_record(c) for c in cycles],
        cycles_changed=cycles_changed,
    )


@router.put(
    "/{period_id}",
    response_model=PeriodSyncResponse,
    status_code=status.HTTP_200_OK,
    summary="Update Calendar Period Range",
)
def put_period(
    period_id: uuid.UUID,
    request: PeriodLogUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PeriodSyncResponse:
    """Update a period date range verifying ownership and re-synchronizing cycles."""
    periods, cycles, cycles_changed = update_period_log(db, current_user.id, period_id, request)
    return PeriodSyncResponse(
        periods=[PeriodLogResponse.from_db_record(p) for p in periods],
        cycles=[CycleResponse.from_db_record(c) for c in cycles],
        cycles_changed=cycles_changed,
    )


@router.delete(
    "/{period_id}",
    response_model=PeriodSyncResponse,
    status_code=status.HTTP_200_OK,
    summary="Delete Calendar Period Range",
)
def delete_period(
    period_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PeriodSyncResponse:
    """Delete a calendar period date range verifying ownership and reconciling cycles."""
    periods, cycles, cycles_changed = delete_period_log(db, current_user.id, period_id)
    return PeriodSyncResponse(
        periods=[PeriodLogResponse.from_db_record(p) for p in periods],
        cycles=[CycleResponse.from_db_record(c) for c in cycles],
        cycles_changed=cycles_changed,
    )
