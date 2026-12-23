"""
LUNA Calendar Period Log Service
================================
Manages calendar-first period date ranges and automatically reconciles completed
chronological menstrual cycles without fabricating missing cycle lengths.
"""

import uuid
from datetime import date
from typing import List, Tuple, Optional
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.db.models.user import User
from backend.app.db.models.cycle import Cycle
from backend.app.db.models.period_log import PeriodLog
from backend.app.schemas.periods import PeriodLogCreateRequest, PeriodLogUpdateRequest
from backend.app.services.exceptions import (
    UserNotFoundError,
    OwnershipError,
    PeriodNotFoundError,
    PeriodOverlapError,
)
from ml.validation import (
    ValidationError,
    MIN_CYCLE_LENGTH,
    MAX_CYCLE_LENGTH,
    MIN_MENSES_LENGTH,
    MAX_MENSES_LENGTH,
    MIN_LUTEAL_DURATION,
)


def _validate_period_dates(start_date: date, end_date: date) -> int:
    """Validate period start/end date order and supported menses duration [1, 15] days."""
    if end_date < start_date:
        raise ValidationError("Period end date cannot precede the start date.")

    duration = (end_date - start_date).days + 1
    if duration < MIN_MENSES_LENGTH or duration > MAX_MENSES_LENGTH:
        raise ValidationError(
            f"Period duration of {duration} days is outside supported tracking bounds "
            f"[{int(MIN_MENSES_LENGTH)}, {int(MAX_MENSES_LENGTH)}] days."
        )
    return duration


def _check_period_conflicts(
    db: Session,
    user_id: uuid.UUID,
    start_date: date,
    end_date: date,
    exclude_period_id: Optional[uuid.UUID] = None,
) -> None:
    """Ensure new/updated period does not overlap or start within < 14 days of another period."""
    stmt = select(PeriodLog).where(PeriodLog.user_id == user_id)
    if exclude_period_id is not None:
        stmt = stmt.where(PeriodLog.id != exclude_period_id)
    existing = list(db.scalars(stmt).all())

    for p in existing:
        if p.start_date <= end_date and start_date <= p.end_date:
            raise PeriodOverlapError(
                f"Selected dates ({start_date.isoformat()} to {end_date.isoformat()}) overlap with "
                f"an existing period ({p.start_date.isoformat()} to {p.end_date.isoformat()})."
            )
        onset_gap = abs((p.start_date - start_date).days)
        if onset_gap < int(MIN_CYCLE_LENGTH):
            raise PeriodOverlapError(
                f"Period start date ({start_date.isoformat()}) is within {onset_gap} days of another "
                f"logged period ({p.start_date.isoformat()}). Select that period to edit its days instead."
            )


def _snapshot_cycles(cycles: List[Cycle]) -> List[tuple]:
    return [
        (c.id, c.cycle_number, c.cycle_length, c.menses_length, c.start_date, c.ovulation_day)
        for c in sorted(cycles, key=lambda item: item.cycle_number)
    ]


def _sync_cycles_from_periods(db: Session, user_id: uuid.UUID) -> Tuple[List[PeriodLog], List[Cycle], bool]:
    """
    Synchronize consecutive PeriodLog records into completed chronological Cycle records.
    Only consecutive periods separated by [14, 70] days produce completed cycles;
    single or trailing ongoing periods stay in period_logs without fabricating cycle lengths.
    """
    periods = list(
        db.scalars(
            select(PeriodLog)
            .where(PeriodLog.user_id == user_id)
            .order_by(PeriodLog.start_date.asc())
        ).all()
    )
    existing_cycles = list(
        db.scalars(
            select(Cycle)
            .where(Cycle.user_id == user_id)
            .order_by(Cycle.cycle_number.asc())
        ).all()
    )
    before_snapshot = _snapshot_cycles(existing_cycles)

    cycles_by_id = {c.id: c for c in existing_cycles}
    linked_ids = {p.completed_cycle_id for p in periods if p.completed_cycle_id}
    unlinked_by_start = {
        c.start_date: c for c in existing_cycles if c.id not in linked_ids and c.start_date is not None
    }

    temp_counter = max([c.cycle_number for c in existing_cycles], default=0) + 1000

    for idx, p in enumerate(periods):
        next_p = periods[idx + 1] if idx + 1 < len(periods) else None
        gap = (next_p.start_date - p.start_date).days if next_p else None
        menses_len = float((p.end_date - p.start_date).days + 1)

        if gap is not None and int(MIN_CYCLE_LENGTH) <= gap <= int(MAX_CYCLE_LENGTH):
            target_cycle: Optional[Cycle] = None
            if p.completed_cycle_id and p.completed_cycle_id in cycles_by_id:
                target_cycle = cycles_by_id[p.completed_cycle_id]
            elif p.start_date in unlinked_by_start:
                target_cycle = unlinked_by_start.pop(p.start_date)
                p.completed_cycle_id = target_cycle.id

            if target_cycle is not None:
                target_cycle.cycle_length = float(gap)
                target_cycle.menses_length = menses_len
                target_cycle.start_date = p.start_date
                if target_cycle.ovulation_day is not None:
                    if (
                        target_cycle.ovulation_day >= float(gap)
                        or (float(gap) - target_cycle.ovulation_day) < MIN_LUTEAL_DURATION
                    ):
                        target_cycle.ovulation_day = None
            else:
                temp_counter += 1
                new_cycle = Cycle(
                    user_id=user_id,
                    cycle_number=temp_counter,
                    cycle_length=float(gap),
                    menses_length=menses_len,
                    start_date=p.start_date,
                    ovulation_day=None,
                )
                db.add(new_cycle)
                db.flush()
                p.completed_cycle_id = new_cycle.id
                cycles_by_id[new_cycle.id] = new_cycle
        else:
            if p.completed_cycle_id and p.completed_cycle_id in cycles_by_id:
                obsolete = cycles_by_id.pop(p.completed_cycle_id)
                p.completed_cycle_id = None
                db.delete(obsolete)

    db.flush()

    # Renumber remaining cycles sequentially (1..N) in two positive passes to respect uq_cycles_user_cycle_number
    all_cycles = list(
        db.scalars(
            select(Cycle)
            .where(Cycle.user_id == user_id)
            .order_by(Cycle.start_date.asc().nulls_first(), Cycle.cycle_number.asc(), Cycle.created_at.asc())
        ).all()
    )

    if any(c.cycle_number != (i + 1) for i, c in enumerate(all_cycles)):
        for i, c in enumerate(all_cycles):
            c.cycle_number = 1_000_000 + i + 1
        db.flush()
        for i, c in enumerate(all_cycles):
            c.cycle_number = i + 1
        db.flush()

    after_snapshot = _snapshot_cycles(all_cycles)
    cycles_changed = before_snapshot != after_snapshot
    return periods, all_cycles, cycles_changed


def get_user_periods(db: Session, user_id: uuid.UUID) -> List[PeriodLog]:
    """Retrieve all calendar period ranges for the user sorted ascending by start_date."""
    user = db.get(User, user_id)
    if not user:
        raise UserNotFoundError(f"User with ID '{user_id}' not found.")

    stmt = (
        select(PeriodLog)
        .where(PeriodLog.user_id == user_id)
        .order_by(PeriodLog.start_date.asc())
    )
    return list(db.scalars(stmt).all())


def create_period_log(
    db: Session,
    user_id: uuid.UUID,
    request: PeriodLogCreateRequest,
) -> Tuple[List[PeriodLog], List[Cycle], bool]:
    """Create a calendar period log and synchronize completed cycles."""
    user = db.get(User, user_id)
    if not user:
        raise UserNotFoundError(f"User with ID '{user_id}' not found.")

    _validate_period_dates(request.start_date, request.end_date)
    _check_period_conflicts(db, user_id, request.start_date, request.end_date)

    period = PeriodLog(
        user_id=user_id,
        start_date=request.start_date,
        end_date=request.end_date,
        notes=request.notes,
    )
    db.add(period)
    db.flush()

    periods, cycles, cycles_changed = _sync_cycles_from_periods(db, user_id)
    db.commit()
    for p in periods:
        db.refresh(p)
    for c in cycles:
        db.refresh(c)
    return periods, cycles, cycles_changed


def update_period_log(
    db: Session,
    user_id: uuid.UUID,
    period_id: uuid.UUID,
    request: PeriodLogUpdateRequest,
) -> Tuple[List[PeriodLog], List[Cycle], bool]:
    """Update a calendar period log verifying ownership and re-synchronizing cycles."""
    period = db.get(PeriodLog, period_id)
    if not period:
        raise PeriodNotFoundError(f"Period log '{period_id}' not found.")
    if period.user_id != user_id:
        raise OwnershipError("Access denied: cannot modify another user's period log.")

    new_start = request.start_date if request.start_date is not None else period.start_date
    new_end = request.end_date if request.end_date is not None else period.end_date

    _validate_period_dates(new_start, new_end)
    _check_period_conflicts(db, user_id, new_start, new_end, exclude_period_id=period.id)

    period.start_date = new_start
    period.end_date = new_end
    if "notes" in request.model_fields_set:
        period.notes = request.notes

    db.flush()
    periods, cycles, cycles_changed = _sync_cycles_from_periods(db, user_id)
    db.commit()
    for p in periods:
        db.refresh(p)
    for c in cycles:
        db.refresh(c)
    return periods, cycles, cycles_changed


def delete_period_log(
    db: Session,
    user_id: uuid.UUID,
    period_id: uuid.UUID,
) -> Tuple[List[PeriodLog], List[Cycle], bool]:
    """Delete a calendar period log verifying ownership and reconciling affected cycles."""
    period = db.get(PeriodLog, period_id)
    if not period:
        raise PeriodNotFoundError(f"Period log '{period_id}' not found.")
    if period.user_id != user_id:
        raise OwnershipError("Access denied: cannot delete another user's period log.")

    linked_cycle_id = period.completed_cycle_id
    db.delete(period)
    db.flush()

    if linked_cycle_id:
        linked_cycle = db.get(Cycle, linked_cycle_id)
        if linked_cycle:
            db.delete(linked_cycle)
            db.flush()

    periods, cycles, cycles_changed = _sync_cycles_from_periods(db, user_id)
    db.commit()
    for p in periods:
        db.refresh(p)
    for c in cycles:
        db.refresh(c)
    return periods, cycles, cycles_changed
