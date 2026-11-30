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
from backend.app.schemas.cycles import CycleCreateRequest, CycleUpdateRequest
from backend.app.services.exceptions import (
    UserNotFoundError,
    DuplicateCycleError,
    CycleNotFoundError,
    OwnershipError,
)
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


def get_cycle_by_id(db: Session, user_id: uuid.UUID, cycle_id: uuid.UUID) -> Cycle:
    """
    Retrieve a specific cycle observation verifying user ownership.

    Args:
        db: Active SQLAlchemy database session.
        user_id: UUID of user requesting the cycle.
        cycle_id: UUID of cycle observation.

    Returns:
        The Cycle ORM instance.

    Raises:
        CycleNotFoundError: If cycle with cycle_id does not exist.
        OwnershipError: If cycle belongs to another user.
    """
    cycle = db.get(Cycle, cycle_id)
    if not cycle:
        raise CycleNotFoundError(f"Cycle with ID '{cycle_id}' not found.")
    if cycle.user_id != user_id:
        raise OwnershipError("Access denied: cannot access another user's cycle.")
    return cycle


def update_cycle(
    db: Session,
    user_id: uuid.UUID,
    cycle_id: uuid.UUID,
    request: CycleUpdateRequest,
) -> Cycle:
    """
    Update an existing completed cycle observation with full domain validation.

    Args:
        db: Active SQLAlchemy database session.
        user_id: UUID of user requesting the update.
        cycle_id: UUID of cycle observation to update.
        request: Validated cycle update fields.

    Returns:
        Updated Cycle ORM instance.

    Raises:
        CycleNotFoundError: If cycle does not exist.
        OwnershipError: If cycle belongs to another user.
        DuplicateCycleError: If updated cycle_number already exists for this user.
        ValidationError: If resulting observation violates domain boundaries.
    """
    cycle = get_cycle_by_id(db, user_id, cycle_id)

    # If cycle_number changed, ensure no duplicate
    if request.cycle_number is not None and request.cycle_number != cycle.cycle_number:
        stmt = select(Cycle).where(
            Cycle.user_id == user_id,
            Cycle.cycle_number == request.cycle_number,
            Cycle.id != cycle_id,
        )
        if db.scalars(stmt).first() is not None:
            raise DuplicateCycleError(
                f"Cycle number {request.cycle_number} already exists for user '{user_id}'."
            )

    # Determine proposed values for full ML schema validation
    new_cycle_number = request.cycle_number if request.cycle_number is not None else cycle.cycle_number
    new_cycle_length = request.cycle_length if request.cycle_length is not None else cycle.cycle_length
    new_ovulation_day = request.ovulation_day if request.ovulation_day is not None else cycle.ovulation_day
    new_menses_length = request.menses_length if request.menses_length is not None else cycle.menses_length
    new_start_date = request.start_date if request.start_date is not None else cycle.start_date

    # Validate against frozen domain validation rules
    ml_record = CycleRecord(
        cycle_number=new_cycle_number,
        cycle_length=new_cycle_length,
        ovulation_day=new_ovulation_day,
        menses_length=new_menses_length,
        start_date=new_start_date.isoformat() if new_start_date else None,
    )
    validate_cycle_record(ml_record)

    # Apply changes
    if request.cycle_number is not None:
        cycle.cycle_number = request.cycle_number
    if request.cycle_length is not None:
        cycle.cycle_length = request.cycle_length
    if "ovulation_day" in request.model_fields_set:
        cycle.ovulation_day = request.ovulation_day
    if "menses_length" in request.model_fields_set:
        cycle.menses_length = request.menses_length
    if "start_date" in request.model_fields_set:
        cycle.start_date = request.start_date

    db.commit()
    db.refresh(cycle)
    return cycle


def delete_cycle(db: Session, user_id: uuid.UUID, cycle_id: uuid.UUID) -> None:
    """
    Delete a cycle observation with user ownership verification.

    Args:
        db: Active SQLAlchemy database session.
        user_id: UUID of user requesting deletion.
        cycle_id: UUID of cycle observation to delete.

    Raises:
        CycleNotFoundError: If cycle does not exist.
        OwnershipError: If cycle belongs to another user.
    """
    cycle = get_cycle_by_id(db, user_id, cycle_id)
    db.delete(cycle)
    db.commit()
