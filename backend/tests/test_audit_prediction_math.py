"""
LUNA Comprehensive Audit: Prediction Mathematical & Invariant Verification Suite
==============================================================================
Tests complete mathematical correctness, domain boundaries, conformal interval
properties, phase coherence constraints, calendar arithmetic, and temporal invariants.
"""

import math
import unittest
from datetime import date, datetime, timedelta, timezone

from ml.schemas import CycleRecord, UserCycleHistory
from ml.feature_engineering import extract_features, determine_maturity_tier
from ml.validation import validate_cycle_record, validate_user_history, ValidationError
from ml.inference import (
    predict_cycle,
    predict_ovulation,
    predict_joint,
    generate_prediction,
    load_frozen_parameters,
)


class TestPredictionMathematicalValidation(unittest.TestCase):
    """Rigorous mathematical and invariant tests for the frozen LUNA prediction engine."""

    @classmethod
    def setUpClass(cls):
        cls.params = load_frozen_parameters()
        cls.mu_c = float(cls.params["cycle_point"]["population_mean"])
        cls.k = float(cls.params["cycle_point"]["k_shrinkage"])
        cls.mu_e = float(cls.params["edo_point"]["population_mean"])

    # ──────────────────────────────────────────────────────────────────────────
    # A. Hand-Calculated Synthetic Verification of Shrinkage Point Predictor
    # ──────────────────────────────────────────────────────────────────────────

    def test_01_cold_start_point_prediction(self):
        """At n=0 (cold start), point estimate must exactly equal population mean (29.2456)."""
        history = UserCycleHistory(cycles=[], client_id="user-cold-start")
        pred = predict_cycle(history, confidence_level=0.90)

        self.assertAlmostEqual(pred.point, self.mu_c, places=4)
        self.assertEqual(pred.point, 29.2456)
        self.assertEqual(pred.maturity_tier, "t=1")

    def test_02_single_observation_hand_calculated_shrinkage(self):
        """
        At n=1 with cycle=28.0:
        w(1) = 1 / (1 + 0.94) = 1 / 1.94 = 0.5154639175...
        Expected y_hat = 0.5154639175 * 28.0 + (1 - 0.5154639175) * 29.2456
                       = 14.43298969 + 14.17066847 = 28.603658...
        """
        history = UserCycleHistory(
            cycles=[CycleRecord(cycle_number=1, cycle_length=28.0)],
            client_id="user-n1",
        )
        pred = predict_cycle(history, confidence_level=0.90)

        w1 = 1.0 / (1.0 + self.k)
        expected_point = w1 * 28.0 + (1.0 - w1) * self.mu_c

        self.assertAlmostEqual(pred.point, expected_point, places=5)
        self.assertAlmostEqual(pred.point, 28.60354, places=4)
        self.assertEqual(pred.maturity_tier, "t=1")

    def test_03_two_observations_hand_calculated_shrinkage(self):
        """
        At n=2 with cycles=[26.0, 30.0], mean = 28.0:
        w(2) = 2 / (2 + 0.94) = 2 / 2.94 = 0.6802721088...
        Expected y_hat = 0.6802721088 * 28.0 + (1 - 0.6802721088) * 29.2456
                       = 19.04761905 + 9.35052971 = 28.398148...
        """
        history = UserCycleHistory(
            cycles=[
                CycleRecord(cycle_number=1, cycle_length=26.0),
                CycleRecord(cycle_number=2, cycle_length=30.0),
            ],
            client_id="user-n2",
        )
        pred = predict_cycle(history, confidence_level=0.90)

        w2 = 2.0 / (2.0 + self.k)
        expected_point = w2 * 28.0 + (1.0 - w2) * self.mu_c

        self.assertAlmostEqual(pred.point, expected_point, places=5)
        self.assertAlmostEqual(pred.point, 28.39825, places=4)
        self.assertEqual(pred.maturity_tier, "t=2")

    def test_04_established_user_shrinkage_asymptotics(self):
        """
        As n -> large (e.g. n=10 with mean=32.0):
        w(10) = 10 / (10 + 0.94) = 10 / 10.94 = 0.91407678...
        Personal history should dominate (>91% weight).
        """
        history = UserCycleHistory(
            cycles=[CycleRecord(cycle_number=i, cycle_length=32.0) for i in range(1, 11)],
            client_id="user-n10",
        )
        pred = predict_cycle(history, confidence_level=0.90)

        w10 = 10.0 / (10.0 + self.k)
        expected_point = w10 * 32.0 + (1.0 - w10) * self.mu_c

        self.assertAlmostEqual(pred.point, expected_point, places=5)
        self.assertGreater(w10, 0.91)
        self.assertEqual(pred.maturity_tier, "t>=4")

    # ──────────────────────────────────────────────────────────────────────────
    # B. Conformal Prediction Interval Properties
    # ──────────────────────────────────────────────────────────────────────────

    def test_05_conformal_interval_ordering_and_symmetry(self):
        """Verify lower < point < upper, width = 2 * half_width, and upper - lower = width."""
        history = UserCycleHistory(
            cycles=[
                CycleRecord(cycle_number=1, cycle_length=27.0),
                CycleRecord(cycle_number=2, cycle_length=29.0),
            ],
            client_id="user-interval",
        )

        for conf in [0.80, 0.90, 0.95]:
            pred = predict_cycle(history, confidence_level=conf)
            iv = pred.interval

            self.assertLess(iv.lower, pred.point)
            self.assertGreater(iv.upper, pred.point)
            self.assertAlmostEqual(iv.upper - iv.lower, iv.width, places=5)
            self.assertAlmostEqual(pred.point - iv.lower, iv.upper - pred.point, places=5)
            self.assertEqual(iv.confidence_level, conf)

    def test_06_interval_width_monotonically_expands_with_confidence(self):
        """Higher nominal confidence must strictly produce wider prediction intervals."""
        history = UserCycleHistory(
            cycles=[
                CycleRecord(cycle_number=1, cycle_length=28.0),
                CycleRecord(cycle_number=2, cycle_length=28.0),
                CycleRecord(cycle_number=3, cycle_length=28.0),
            ],
            client_id="user-mono",
        )

        pred_80 = predict_cycle(history, confidence_level=0.80)
        pred_90 = predict_cycle(history, confidence_level=0.90)
        pred_95 = predict_cycle(history, confidence_level=0.95)

        self.assertLess(pred_80.interval.width, pred_90.interval.width)
        self.assertLess(pred_90.interval.width, pred_95.interval.width)

    def test_07_unsupported_confidence_level_raises_error(self):
        """Unsupported confidence levels (e.g. 0.50, 0.99) must raise ValueError."""
        history = UserCycleHistory(cycles=[], client_id="user-unsupported-conf")
        with self.assertRaises(ValueError):
            predict_cycle(history, confidence_level=0.50)
        with self.assertRaises(ValueError):
            predict_cycle(history, confidence_level=0.99)

    # ──────────────────────────────────────────────────────────────────────────
    # C. Ovulation (EDO) Prediction & Fallback Logic
    # ──────────────────────────────────────────────────────────────────────────

    def test_08_ovulation_without_edo_history_uses_fallback_population_mean(self):
        """When no cycles have ovulation_day logged, EDO must fall back to 15.8711 with is_fallback=True."""
        history = UserCycleHistory(
            cycles=[
                CycleRecord(cycle_number=1, cycle_length=28.0, ovulation_day=None),
                CycleRecord(cycle_number=2, cycle_length=30.0, ovulation_day=None),
            ],
            client_id="user-no-edo",
        )
        pred = predict_ovulation(history, confidence_level=0.90)

        self.assertTrue(pred.is_fallback)
        self.assertAlmostEqual(pred.point, self.mu_e, places=4)
        self.assertEqual(pred.point, 15.8711)

    def test_09_ovulation_with_edo_history_uses_participant_historical_mean(self):
        """When user logs ovulation observations, point prediction is the exact arithmetic mean with is_fallback=False."""
        history = UserCycleHistory(
            cycles=[
                CycleRecord(cycle_number=1, cycle_length=28.0, ovulation_day=14.0),
                CycleRecord(cycle_number=2, cycle_length=30.0, ovulation_day=16.0),
                CycleRecord(cycle_number=3, cycle_length=29.0, ovulation_day=None),  # Missing EDO ignored in mean
            ],
            client_id="user-with-edo",
        )
        pred = predict_ovulation(history, confidence_level=0.90)

        self.assertFalse(pred.is_fallback)
        self.assertAlmostEqual(pred.point, 15.0, places=5)  # (14 + 16) / 2 = 15.0

    # ──────────────────────────────────────────────────────────────────────────
    # D. Joint Phase Prediction & Coherence Constraints (Exp 09B / 09C)
    # ──────────────────────────────────────────────────────────────────────────

    def test_10_joint_region_area_and_bounds_structure(self):
        """Joint region must form a valid 2D bounding box with positive area and min_implied_luteal."""
        history = UserCycleHistory(
            cycles=[CycleRecord(cycle_number=1, cycle_length=28.0, ovulation_day=14.0)],
            client_id="user-joint",
        )
        joint = predict_joint(history, confidence_level=0.90)

        self.assertLess(joint.cycle_lower, joint.cycle_upper)
        self.assertLess(joint.ovulation_lower, joint.ovulation_upper)
        self.assertGreater(joint.area, 0.0)
        self.assertGreaterEqual(joint.min_implied_luteal, 1.0)

    def test_11_coherence_constraint_cuts_infeasible_region(self):
        """
        When rectangular lower-right corner (c_lower - e_upper) < 1.0 day:
        physiological constraint must be triggered, min_implied_luteal set to 1.0,
        and area reduced by the triangular cut.
        """
        # Create an artificial short-cycle history that puts cycle_point close to ovulation_point
        # e.g., cycle=20.0, ovulation=17.0
        history = UserCycleHistory(
            cycles=[
                CycleRecord(cycle_number=1, cycle_length=20.0, ovulation_day=17.0),
                CycleRecord(cycle_number=2, cycle_length=20.0, ovulation_day=17.0),
                CycleRecord(cycle_number=3, cycle_length=20.0, ovulation_day=17.0),
                CycleRecord(cycle_number=4, cycle_length=20.0, ovulation_day=17.0),
            ],
            client_id="user-tight-luteal",
        )
        joint = predict_joint(history, confidence_level=0.95)

        # At 95% confidence with tight luteal, rectangular lower-right corner violates >=1.0 day
        self.assertTrue(joint.coherence_constraint_applied)
        self.assertEqual(joint.min_implied_luteal, 1.0)
        rect_area = (joint.cycle_upper - joint.cycle_lower) * (joint.ovulation_upper - joint.ovulation_lower)
        self.assertLess(joint.area, rect_area)

    # ──────────────────────────────────────────────────────────────────────────
    # E. Determinism and Idempotence
    # ──────────────────────────────────────────────────────────────────────────

    def test_12_predictions_are_strictly_deterministic(self):
        """Generating prediction 50 times with identical input must produce identical results."""
        history = UserCycleHistory(
            cycles=[
                CycleRecord(cycle_number=1, cycle_length=27.5, ovulation_day=13.5),
                CycleRecord(cycle_number=2, cycle_length=28.5, ovulation_day=14.5),
            ],
            client_id="user-deterministic",
        )

        first_res = generate_prediction(history, confidence_level=0.90)

        for _ in range(50):
            res = generate_prediction(history, confidence_level=0.90)
            self.assertEqual(res.cycle_length.point, first_res.cycle_length.point)
            self.assertEqual(res.cycle_length.interval.lower, first_res.cycle_length.interval.lower)
            self.assertEqual(res.cycle_length.interval.upper, first_res.cycle_length.interval.upper)
            self.assertEqual(res.ovulation_day.point, first_res.ovulation_day.point)
            self.assertEqual(res.joint_prediction.area, first_res.joint_prediction.area)

    # ──────────────────────────────────────────────────────────────────────────
    # F. Date Arithmetic Verification Across Boundaries
    # ──────────────────────────────────────────────────────────────────────────

    def test_13_leap_year_february_date_arithmetic(self):
        """Verify cycle duration date additions across February in leap (2024) vs non-leap (2023) years."""
        # 2024 is a leap year (Feb has 29 days)
        leap_start = date(2024, 2, 1)
        leap_next = leap_start + timedelta(days=28)
        self.assertEqual(leap_next, date(2024, 2, 29))

        leap_next_29 = leap_start + timedelta(days=29)
        self.assertEqual(leap_next_29, date(2024, 3, 1))

        # 2023 is non-leap (Feb has 28 days)
        non_leap_start = date(2023, 2, 1)
        non_leap_next = non_leap_start + timedelta(days=28)
        self.assertEqual(non_leap_next, date(2023, 3, 1))

    def test_14_year_boundary_date_arithmetic(self):
        """Verify cycle duration date additions across year boundaries (December to January)."""
        dec_start = date(2025, 12, 15)
        # 28 days later: 16 days remaining in Dec (Dec 15 -> Dec 31) + 12 days in Jan -> Jan 12, 2026
        next_onset = dec_start + timedelta(days=28)
        self.assertEqual(next_onset, date(2026, 1, 12))


if __name__ == "__main__":
    unittest.main()
