"""
LUNA Cycle Service
==================
Handles cycle creation, defensive validation, and chronological history retrieval.
"""

import uuid
from typing import List
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.db.models.user import User
from backend.app.db.models.cycle import Cycle
from backend.app.schemas.cycles import CycleCreateRequest
from backend.app.services.exceptions import UserNotFoundError, DuplicateCycleError
from ml.schemas import CycleRecord
from ml.validation import validate_cycle_record


def create_cycle(db: Session, request: CycleCreateRequest) -> Cycle:
    """
    Validate and persist a completed menstrual cycle observation for a user.

    Args:
        db: Active SQLAlchemy database session.
        request: Validated cycle creation request.

    Returns:
        Persisted SQLAlchemy Cycle instance.

    Raises:
        UserNotFoundError: If referenced user does not exist.
        DuplicateCycleError: If user already has a cycle with this cycle_number.
        ValidationError: If observation violates application data-quality constraints.
    """
    # 1. Verify user exists
    user = db.get(User, request.user_id)
    if not user:
        raise UserNotFoundError(f"User with ID '{request.user_id}' not found.")

    # 2. Check for duplicate cycle number
    stmt = select(Cycle).where(
        Cycle.user_id == request.user_id,
        Cycle.cycle_number == request.cycle_number,
    )
    if db.scalars(stmt).first() is not None:
        raise DuplicateCycleError(
            f"Cycle number {request.cycle_number} already exists for user '{request.user_id}'."
        )

    # 3. Defensive domain validation using frozen ML validation rules
    ml_record = CycleRecord(
        cycle_number=request.cycle_number,
        cycle_length=request.cycle_length,
        ovulation_day=request.ovulation_day,
        menses_length=request.menses_length,
        start_date=request.start_date.isoformat() if request.start_date else None,
    )
    validate_cycle_record(ml_record)

    # 4. Create and persist ORM instance
    cycle = Cycle(
        user_id=request.user_id,
        cycle_number=request.cycle_number,
        cycle_length=request.cycle_length,
        ovulation_day=request.ovulation_day,
        menses_length=request.menses_length,
        start_date=request.start_date,
    )
    db.add(cycle)
    db.commit()
    db.refresh(cycle)
    return cycle


def get_user_cycles(db: Session, user_id: uuid.UUID) -> List[Cycle]:
    """
    Retrieve all completed cycle observations for a user sorted in strict chronological order.

    Args:
        db: Active SQLAlchemy database session.
        user_id: UUID of user whose cycles to retrieve.

    Returns:
        List of Cycle instances sorted ascending by cycle_number.

    Raises:
        UserNotFoundError: If referenced user does not exist.
    """
    user = db.get(User, user_id)
    if not user:
        raise UserNotFoundError(f"User with ID '{user_id}' not found.")

    stmt = select(Cycle).where(Cycle.user_id == user_id).order_by(Cycle.cycle_number.asc())
    return list(db.scalars(stmt).all())
