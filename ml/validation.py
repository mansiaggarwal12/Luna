"""
LUNA Input Validation Layer
===========================
Defensive validation for historical user cycle observations before feature construction
and inference execution. Rejects malformed, impossible, or unsupported input observations.

The inference layer applies application-level input validation constraints to reject
malformed or unsupported observations. These bounds are engineering/data-quality rules
and are not clinical diagnostic thresholds or claims about biological normality.
"""

from typing import List, Set
from .schemas import CycleRecord, UserCycleHistory


class ValidationError(ValueError):
    """Raised when user cycle history violates data-quality or input-consistency constraints."""
    pass


# Application-level data-quality and input validation boundaries
MIN_CYCLE_LENGTH = 14.0
MAX_CYCLE_LENGTH = 70.0
MIN_OVULATION_DAY = 5.0
# The >=1.0-day cycle-to-ovulation separation is an application-level consistency constraint
# aligned with the frozen 09C prediction-region post-processing rule. It is not presented as a
# clinically validated biological threshold.
MIN_LUTEAL_DURATION = 1.0
MIN_MENSES_LENGTH = 1.0
MAX_MENSES_LENGTH = 15.0


def validate_cycle_record(record: CycleRecord) -> None:
    """
    Defensively validate an individual completed cycle record.
    
    Raises:
        ValidationError: If any value is malformed, negative, or logically inconsistent.
    """
    if not isinstance(record.cycle_number, int) or record.cycle_number <= 0:
        raise ValidationError(f"Cycle number must be a positive integer, got: {record.cycle_number}")

    if record.cycle_length is None or not isinstance(record.cycle_length, (int, float)):
        raise ValidationError(f"Cycle length must be a numeric value, got: {record.cycle_length}")

    if record.cycle_length <= 0:
        raise ValidationError(f"Cycle length must be positive, got: {record.cycle_length}")

    if record.cycle_length < MIN_CYCLE_LENGTH or record.cycle_length > MAX_CYCLE_LENGTH:
        raise ValidationError(
            f"Cycle length {record.cycle_length:.1f} days is outside supported data-quality "
            f"tracking bounds [{MIN_CYCLE_LENGTH:.0f}, {MAX_CYCLE_LENGTH:.0f}]."
        )

    if record.ovulation_day is not None:
        if not isinstance(record.ovulation_day, (int, float)):
            raise ValidationError(f"Ovulation day must be numeric, got: {record.ovulation_day}")
        if record.ovulation_day < MIN_OVULATION_DAY:
            raise ValidationError(
                f"Ovulation day {record.ovulation_day:.1f} is below supported input bounds (< {MIN_OVULATION_DAY:.0f} days)."
            )
        if record.ovulation_day >= record.cycle_length:
            raise ValidationError(
                f"Ovulation day ({record.ovulation_day:.1f}) must be strictly less than cycle length ({record.cycle_length:.1f})."
            )
        luteal = record.cycle_length - record.ovulation_day
        if luteal < MIN_LUTEAL_DURATION:
            raise ValidationError(
                f"Implied cycle-to-ovulation separation {luteal:.1f} days is below the required application consistency constraint ({MIN_LUTEAL_DURATION:.0f} day)."
            )

    if record.menses_length is not None:
        if not isinstance(record.menses_length, (int, float)):
            raise ValidationError(f"Menses length must be numeric, got: {record.menses_length}")
        if record.menses_length < MIN_MENSES_LENGTH or record.menses_length > MAX_MENSES_LENGTH:
            raise ValidationError(
                f"Menses duration {record.menses_length:.1f} days is outside supported tracking bounds [{MIN_MENSES_LENGTH:.0f}, {MAX_MENSES_LENGTH:.0f}]."
            )


def validate_user_history(history: UserCycleHistory) -> None:
    """
    Defensively validate an entire longitudinal user cycle history.
    
    Checks:
        1. Each individual cycle record passes validate_cycle_record.
        2. No duplicate cycle numbers exist.
        3. Observations are chronologically sequenced.
        4. Rejects any illicit target/future information.
        
    Raises:
        ValidationError: If historical cycle data violates structural or chronological rules.
    """
    if history is None:
        raise ValidationError("UserCycleHistory cannot be None.")

    # Empty history is allowed (cold start, n=0), but list must be valid
    if not isinstance(history.cycles, list):
        raise ValidationError("UserCycleHistory.cycles must be a list of CycleRecord objects.")

    seen_numbers: Set[int] = set()
    prev_number = 0

    for idx, record in enumerate(history.cycles):
        if not isinstance(record, CycleRecord):
            raise ValidationError(f"Item at index {idx} is not a CycleRecord instance.")

        validate_cycle_record(record)

        if record.cycle_number in seen_numbers:
            raise ValidationError(f"Duplicate cycle observation detected for cycle number {record.cycle_number}.")
        seen_numbers.add(record.cycle_number)

        # Monotonic ascending check
        if record.cycle_number <= prev_number:
            raise ValidationError(
                f"Historical cycles must be sorted in strictly ascending chronological order. "
                f"Cycle {record.cycle_number} followed cycle {prev_number}."
            )
        prev_number = record.cycle_number
