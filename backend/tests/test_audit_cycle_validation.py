"""
LUNA Comprehensive Audit: Menstrual Cycle Data Validation Suite
==============================================================
Validates application domain boundaries, biological plausibility constraints,
defensive quality rules, and chronological ordering invariants.
"""

import unittest
from ml.schemas import CycleRecord, UserCycleHistory
from ml.validation import (
    validate_cycle_record,
    validate_user_history,
    ValidationError,
    MIN_CYCLE_LENGTH,
    MAX_CYCLE_LENGTH,
    MIN_OVULATION_DAY,
    MIN_LUTEAL_DURATION,
    MIN_MENSES_LENGTH,
    MAX_MENSES_LENGTH,
)


class TestCycleDataValidationAudit(unittest.TestCase):
    """Rigorous boundary and constraint validation for menstrual cycle observations."""

    # ──────────────────────────────────────────────────────────────────────────
    # A. Cycle Length Boundary Validation [14.0, 70.0]
    # ──────────────────────────────────────────────────────────────────────────

    def test_01_valid_cycle_lengths_accepted(self):
        """Boundary values 14.0, 28.0, and 70.0 must be accepted."""
        for length in [14.0, 28.0, 70.0]:
            record = CycleRecord(cycle_number=1, cycle_length=length)
            try:
                validate_cycle_record(record)
            except ValidationError as e:
                self.fail(f"Valid cycle length {length} was unexpectedly rejected: {e}")

    def test_02_cycle_length_below_minimum_rejected(self):
        """Lengths below 14.0d (e.g. 13.9, 5.0, 0.0, -10.0) must be rejected with ValidationError."""
        for length in [13.9, 5.0, 0.0, -10.0]:
            record = CycleRecord(cycle_number=1, cycle_length=length)
            with self.assertRaises(ValidationError) as ctx:
                validate_cycle_record(record)
            self.assertTrue(
                "outside supported" in str(ctx.exception) or "must be positive" in str(ctx.exception)
            )

    def test_03_cycle_length_above_maximum_rejected(self):
        """Lengths above 70.0d (e.g. 70.1, 90.0, 150.0) must be rejected with ValidationError."""
        for length in [70.1, 90.0, 150.0]:
            record = CycleRecord(cycle_number=1, cycle_length=length)
            with self.assertRaises(ValidationError) as ctx:
                validate_cycle_record(record)
            self.assertIn("outside supported", str(ctx.exception))

    # ──────────────────────────────────────────────────────────────────────────
    # B. Ovulation Day (EDO) Boundary Validation [5.0, cycle_length - 1.0]
    # ──────────────────────────────────────────────────────────────────────────

    def test_04_valid_ovulation_days_accepted(self):
        """Valid ovulation days within [5.0, cycle_length - 1.0] must be accepted."""
        record = CycleRecord(cycle_number=1, cycle_length=28.0, ovulation_day=14.0)
        validate_cycle_record(record)

        # Boundary at minimum ovulation day (5.0) on a 28d cycle
        record_min_edo = CycleRecord(cycle_number=1, cycle_length=28.0, ovulation_day=5.0)
        validate_cycle_record(record_min_edo)

        # Boundary at maximum ovulation day (27.0 on a 28d cycle -> luteal = 1.0d)
        record_max_edo = CycleRecord(cycle_number=1, cycle_length=28.0, ovulation_day=27.0)
        validate_cycle_record(record_max_edo)

    def test_05_ovulation_day_below_minimum_rejected(self):
        """Ovulation days below 5.0 (e.g. 4.9, 2.0, 0.0, -1.0) must be rejected."""
        for edo in [4.9, 2.0, 0.0, -1.0]:
            record = CycleRecord(cycle_number=1, cycle_length=28.0, ovulation_day=edo)
            with self.assertRaises(ValidationError) as ctx:
                validate_cycle_record(record)
            self.assertIn("below supported input bounds", str(ctx.exception))

    def test_06_ovulation_day_greater_or_equal_to_cycle_length_rejected(self):
        """Ovulation day >= cycle length (e.g. 28d cycle with EDO 28.0 or 30.0) must be rejected."""
        record_equal = CycleRecord(cycle_number=1, cycle_length=28.0, ovulation_day=28.0)
        with self.assertRaises(ValidationError) as ctx:
            validate_cycle_record(record_equal)
        self.assertIn("must be strictly less than", str(ctx.exception))

        record_greater = CycleRecord(cycle_number=1, cycle_length=28.0, ovulation_day=30.0)
        with self.assertRaises(ValidationError) as ctx:
            validate_cycle_record(record_greater)
        self.assertIn("must be strictly less than", str(ctx.exception))

    def test_07_luteal_duration_below_application_minimum_rejected(self):
        """
        Cycle length - ovulation day < 1.0 day (e.g. 28.0d cycle with 27.5d ovulation -> luteal 0.5d)
        must be rejected per the application consistency constraint.
        """
        record = CycleRecord(cycle_number=1, cycle_length=28.0, ovulation_day=27.5)
        with self.assertRaises(ValidationError) as ctx:
            validate_cycle_record(record)
        self.assertIn("below the required application consistency constraint", str(ctx.exception))

    # ──────────────────────────────────────────────────────────────────────────
    # C. Menses Length Boundary Validation [1.0, 15.0]
    # ──────────────────────────────────────────────────────────────────────────

    def test_08_valid_menses_durations_accepted(self):
        """Menses durations 1.0, 5.0, and 15.0 must be accepted."""
        for menses in [1.0, 5.0, 15.0]:
            record = CycleRecord(cycle_number=1, cycle_length=28.0, menses_length=menses)
            validate_cycle_record(record)

    def test_09_menses_duration_out_of_bounds_rejected(self):
        """Menses durations below 1.0 (e.g. 0.9, 0.0) or above 15.0 (e.g. 15.1, 20.0) must be rejected."""
        for menses in [0.9, 0.0, -2.0, 15.1, 25.0]:
            record = CycleRecord(cycle_number=1, cycle_length=28.0, menses_length=menses)
            with self.assertRaises(ValidationError) as ctx:
                validate_cycle_record(record)
            self.assertIn("outside supported tracking bounds", str(ctx.exception))

    # ──────────────────────────────────────────────────────────────────────────
    # D. Longitudinal History Integrity & Chronological Ordering
    # ──────────────────────────────────────────────────────────────────────────

    def test_10_chronologically_ordered_history_accepted(self):
        """Chronologically ordered sequential cycles (cycle 1, 2, 3) must be accepted."""
        history = UserCycleHistory(
            cycles=[
                CycleRecord(cycle_number=1, cycle_length=27.0),
                CycleRecord(cycle_number=2, cycle_length=28.0),
                CycleRecord(cycle_number=3, cycle_length=29.0),
            ],
            client_id="user-valid-seq",
        )
        validate_user_history(history)

    def test_11_duplicate_cycle_numbers_in_history_rejected(self):
        """History containing duplicate cycle numbers (e.g. 1, 2, 2) must be rejected."""
        history = UserCycleHistory(
            cycles=[
                CycleRecord(cycle_number=1, cycle_length=27.0),
                CycleRecord(cycle_number=2, cycle_length=28.0),
                CycleRecord(cycle_number=2, cycle_length=29.0),
            ],
            client_id="user-dup-seq",
        )
        with self.assertRaises(ValidationError) as ctx:
            validate_user_history(history)
        self.assertIn("Duplicate cycle observation", str(ctx.exception))

    def test_12_out_of_order_cycle_numbers_rejected(self):
        """History with out-of-order cycle numbers (e.g. cycle 2 before cycle 1) must be rejected."""
        history = UserCycleHistory(
            cycles=[
                CycleRecord(cycle_number=2, cycle_length=28.0),
                CycleRecord(cycle_number=1, cycle_length=27.0),
            ],
            client_id="user-unordered",
        )
        with self.assertRaises(ValidationError) as ctx:
            validate_user_history(history)
        self.assertIn("strictly ascending chronological order", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
