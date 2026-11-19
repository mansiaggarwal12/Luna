"""
LUNA Production ML Inference Unit Tests
=======================================
Comprehensive test suite verifying the frozen ML inference layer across:
  - Test 1: Mature user with sufficient cycle history (n >= 4)
  - Test 2: Cold-start user (n = 0)
  - Test 3: Single-history observation (n = 1)
  - Test 4: Missing EDO history (graceful fallback)
  - Test 5: Repeated historical cycles (duplicate rejection)
  - Test 6: Invalid cycle length (bounds enforcement)
  - Test 7: Temporal leakage prevention
  - Test 8: Deterministic output
  - Test 9: Prediction interval ordering (lower <= point <= upper)
  - Test 10: Joint prediction structure (09B & 09C coherence)
  - Test 11: Model/calibration provenance metadata
"""

import unittest
from datetime import datetime

from ml.schemas import CycleRecord, UserCycleHistory
from ml.validation import ValidationError
from ml.inference import (
    predict_cycle,
    predict_ovulation,
    predict_joint,
    generate_prediction,
    SUPPORTED_CONFIDENCE_LEVELS,
)


class TestLunaInferenceLayer(unittest.TestCase):

    def setUp(self):
        # Mature user fixture: 5 completed regular cycles
        self.mature_history = UserCycleHistory(
            client_id="user_mature_001",
            cycles=[
                CycleRecord(cycle_number=1, cycle_length=28.0, ovulation_day=14.0, menses_length=5.0),
                CycleRecord(cycle_number=2, cycle_length=29.0, ovulation_day=15.0, menses_length=5.0),
                CycleRecord(cycle_number=3, cycle_length=30.0, ovulation_day=16.0, menses_length=6.0),
                CycleRecord(cycle_number=4, cycle_length=28.0, ovulation_day=14.0, menses_length=5.0),
                CycleRecord(cycle_number=5, cycle_length=29.0, ovulation_day=15.0, menses_length=5.0),
            ]
        )

        # Cold start user fixture (n=0)
        self.cold_start_history = UserCycleHistory(
            client_id="user_cold_start_002",
            cycles=[]
        )

        # Single observation fixture (n=1)
        self.single_history = UserCycleHistory(
            client_id="user_single_003",
            cycles=[
                CycleRecord(cycle_number=1, cycle_length=32.0, ovulation_day=17.0, menses_length=5.0)
            ]
        )

    # ──────────────────────────────────────────────────────────────────────────
    # Test 1: Mature user with sufficient cycle history
    # ──────────────────────────────────────────────────────────────────────────
    def test_01_mature_user(self):
        result = generate_prediction(self.mature_history, confidence_level=0.90)

        # 5 cycles: historical mean = 28.8d, population mean = 29.2456d
        # w(5) = 5 / (5 + 0.94) = 5 / 5.94 ~= 0.84175
        # Expected point ~= 0.84175 * 28.8 + (1 - 0.84175) * 29.2456 ~= 28.8705d
        self.assertAlmostEqual(result.cycle_length.point, 28.8705, places=3)
        self.assertEqual(result.cycle_length.maturity_tier, "t>=4")
        
        # 05B mature 90% half-width is 4.5059d (width = 9.0118d)
        self.assertAlmostEqual(result.cycle_length.interval.width, 9.0118, places=3)
        
        # EDO: historical mean = 14.8d
        self.assertAlmostEqual(result.ovulation_day.point, 14.8, places=3)
        self.assertFalse(result.ovulation_day.is_fallback)
        # 07B mature 90% half-width is 3.8527d (width = 7.7054d)
        self.assertAlmostEqual(result.ovulation_day.interval.width, 7.7054, places=3)

        self.assertEqual(result.metadata.maturity_level, "t>=4")
        self.assertEqual(result.metadata.history_count, 5)
        self.assertEqual(result.metadata.edo_history_count, 5)
        self.assertFalse(result.metadata.is_cold_start)

    # ──────────────────────────────────────────────────────────────────────────
    # Test 2: Cold-start user
    # ──────────────────────────────────────────────────────────────────────────
    def test_02_cold_start_user(self):
        result = generate_prediction(self.cold_start_history, confidence_level=0.90)

        # n=0: Point predictions must fall back to validated population centers
        self.assertAlmostEqual(result.cycle_length.point, 29.2456, places=3)
        self.assertAlmostEqual(result.ovulation_day.point, 15.8711, places=3)
        self.assertTrue(result.ovulation_day.is_fallback)

        # Maturity tier must be t=1 for cold-start conformal lookup
        self.assertEqual(result.cycle_length.maturity_tier, "t=1")
        self.assertEqual(result.ovulation_day.maturity_tier, "t=1")

        # Cold-start interval widths (t=1: 05B half-width 5.8630d, 07B half-width 5.8120d)
        self.assertAlmostEqual(result.cycle_length.interval.width, 11.7260, places=3)
        self.assertAlmostEqual(result.ovulation_day.interval.width, 11.6240, places=3)

        self.assertTrue(result.metadata.is_cold_start)
        self.assertEqual(result.metadata.history_count, 0)
        self.assertEqual(result.metadata.edo_history_count, 0)

    # ──────────────────────────────────────────────────────────────────────────
    # Test 3: Single-history observation
    # ──────────────────────────────────────────────────────────────────────────
    def test_03_single_history_observation(self):
        result = generate_prediction(self.single_history, confidence_level=0.90)

        # n=1: w(1) = 1 / (1 + 0.94) = 1 / 1.94 = 0.5154639...
        # Point = w(1) * 32.0 + (1 - w(1)) * 29.2456 = 30.6654d
        self.assertAlmostEqual(result.cycle_length.point, 30.6654, places=3)
        self.assertEqual(result.cycle_length.maturity_tier, "t=1")

        # EDO point should use single observation = 17.0d
        self.assertAlmostEqual(result.ovulation_day.point, 17.0, places=3)
        self.assertFalse(result.ovulation_day.is_fallback)

        self.assertFalse(result.metadata.is_cold_start)
        self.assertEqual(result.metadata.history_count, 1)

    # ──────────────────────────────────────────────────────────────────────────
    # Test 4: Missing EDO history
    # ──────────────────────────────────────────────────────────────────────────
    def test_04_missing_edo_history(self):
        # User tracked 3 cycle lengths, but no ovulation monitor readings
        history_no_edo = UserCycleHistory(
            client_id="user_no_edo",
            cycles=[
                CycleRecord(cycle_number=1, cycle_length=27.0, ovulation_day=None),
                CycleRecord(cycle_number=2, cycle_length=28.0, ovulation_day=None),
                CycleRecord(cycle_number=3, cycle_length=29.0, ovulation_day=None),
            ]
        )
        result = generate_prediction(history_no_edo, confidence_level=0.90)

        # Cycle prediction uses personal history (H_c = 28.0d, n=3, w(3)=3/3.94)
        self.assertAlmostEqual(result.cycle_length.point, 28.2974, places=3)
        self.assertEqual(result.cycle_length.maturity_tier, "t=3")

        # EDO prediction must fall back to population mean mu_e = 15.8711d
        self.assertAlmostEqual(result.ovulation_day.point, 15.8711, places=3)
        self.assertTrue(result.ovulation_day.is_fallback)
        self.assertEqual(result.metadata.edo_history_count, 0)
        self.assertEqual(result.metadata.history_count, 3)

    # ──────────────────────────────────────────────────────────────────────────
    # Test 5: Repeated historical cycles (Duplicate rejection)
    # ──────────────────────────────────────────────────────────────────────────
    def test_05_repeated_historical_cycles(self):
        history_duplicates = UserCycleHistory(
            cycles=[
                CycleRecord(cycle_number=1, cycle_length=28.0),
                CycleRecord(cycle_number=2, cycle_length=29.0),
                CycleRecord(cycle_number=2, cycle_length=28.0),  # Duplicate cycle 2
            ]
        )
        with self.assertRaises(ValidationError) as ctx:
            generate_prediction(history_duplicates)
        self.assertIn("Duplicate cycle observation", str(ctx.exception))

    # ──────────────────────────────────────────────────────────────────────────
    # Test 6: Invalid cycle length (Bounds enforcement)
    # ──────────────────────────────────────────────────────────────────────────
    def test_06_invalid_cycle_length(self):
        # Negative cycle length
        with self.assertRaises(ValidationError):
            generate_prediction(UserCycleHistory(cycles=[CycleRecord(cycle_number=1, cycle_length=-28.0)]))

        # Unsupported short cycle (< 14 days)
        with self.assertRaises(ValidationError):
            generate_prediction(UserCycleHistory(cycles=[CycleRecord(cycle_number=1, cycle_length=10.0)]))

        # Unsupported long cycle (> 70 days)
        with self.assertRaises(ValidationError):
            generate_prediction(UserCycleHistory(cycles=[CycleRecord(cycle_number=1, cycle_length=85.0)]))

        # Ovulation day exceeding cycle length
        with self.assertRaises(ValidationError):
            generate_prediction(UserCycleHistory(
                cycles=[CycleRecord(cycle_number=1, cycle_length=28.0, ovulation_day=30.0)]
            ))

        # Non-monotonic cycle numbers
        with self.assertRaises(ValidationError):
            generate_prediction(UserCycleHistory(
                cycles=[
                    CycleRecord(cycle_number=2, cycle_length=28.0),
                    CycleRecord(cycle_number=1, cycle_length=29.0),
                ]
            ))

    # ──────────────────────────────────────────────────────────────────────────
    # Test 7: Temporal leakage prevention
    # ──────────────────────────────────────────────────────────────────────────
    def test_07_temporal_leakage_prevention(self):
        # Verify that prediction at cycle t uses strictly cycles 1..t
        hist_t3 = UserCycleHistory(cycles=self.mature_history.cycles[:3])
        pred_t3 = generate_prediction(hist_t3, confidence_level=0.90)

        # Adding cycle 4 and cycle 5 must NOT affect the historical subset of cycles 1..3
        hist_t4 = UserCycleHistory(cycles=self.mature_history.cycles[:4])
        pred_t4 = generate_prediction(hist_t4, confidence_level=0.90)

        # Since cycle 4 had cycle_length 28.0 (lower than H_c of 29.0), pred_t4 cycle point must shift
        self.assertNotEqual(pred_t3.cycle_length.point, pred_t4.cycle_length.point)

        # Confirm that CycleRecord does not accept target labels
        with self.assertRaises(TypeError):
            CycleRecord(cycle_number=1, cycle_length=28.0, target_next_cycle_length=29.0)  # type: ignore

    # ──────────────────────────────────────────────────────────────────────────
    # Test 8: Deterministic output
    # Repeated calls with identical inputs produce identical prediction values and metadata.
    # ──────────────────────────────────────────────────────────────────────────
    def test_08_deterministic_output(self):
        pred_1 = generate_prediction(self.mature_history, confidence_level=0.90)
        pred_2 = generate_prediction(self.mature_history, confidence_level=0.90)

        self.assertEqual(pred_1.cycle_length.point, pred_2.cycle_length.point)
        self.assertEqual(pred_1.cycle_length.interval.lower, pred_2.cycle_length.interval.lower)
        self.assertEqual(pred_1.cycle_length.interval.upper, pred_2.cycle_length.interval.upper)
        self.assertEqual(pred_1.ovulation_day.point, pred_2.ovulation_day.point)
        self.assertEqual(pred_1.ovulation_day.interval.lower, pred_2.ovulation_day.interval.lower)
        self.assertEqual(pred_1.ovulation_day.interval.upper, pred_2.ovulation_day.interval.upper)
        self.assertEqual(pred_1.joint_prediction.area, pred_2.joint_prediction.area)
        self.assertEqual(pred_1.joint_prediction.coherence_constraint_applied,
                         pred_2.joint_prediction.coherence_constraint_applied)
        self.assertEqual(pred_1.metadata.history_count, pred_2.metadata.history_count)
        self.assertEqual(pred_1.metadata.maturity_level, pred_2.metadata.maturity_level)
        self.assertEqual(pred_1.metadata.model_version, pred_2.metadata.model_version)
        self.assertEqual(pred_1.metadata.calibration_version, pred_2.metadata.calibration_version)

    # ──────────────────────────────────────────────────────────────────────────
    # Test 9: Prediction interval ordering (lower <= point <= upper)
    # ──────────────────────────────────────────────────────────────────────────
    def test_09_prediction_interval_ordering(self):
        histories = [self.cold_start_history, self.single_history, self.mature_history]
        
        for hist in histories:
            for lvl in SUPPORTED_CONFIDENCE_LEVELS:
                cycle_p = predict_cycle(hist, confidence_level=lvl)
                self.assertLessEqual(cycle_p.interval.lower, cycle_p.point)
                self.assertLessEqual(cycle_p.point, cycle_p.interval.upper)

                edo_p = predict_ovulation(hist, confidence_level=lvl)
                self.assertLessEqual(edo_p.interval.lower, edo_p.point)
                self.assertLessEqual(edo_p.point, edo_p.interval.upper)

                joint_p = predict_joint(hist, confidence_level=lvl)
                self.assertLessEqual(joint_p.cycle_lower, joint_p.cycle_upper)
                self.assertLessEqual(joint_p.ovulation_lower, joint_p.ovulation_upper)

    # ──────────────────────────────────────────────────────────────────────────
    # Test 10: Joint prediction structure & 09C coherence constraint
    # ──────────────────────────────────────────────────────────────────────────
    def test_10_joint_prediction_structure(self):
        # Case A: Normal mature user where lower cycle - upper EDO >= 1.0
        joint_normal = predict_joint(self.mature_history, confidence_level=0.90)
        # Cycle: 28.87 +- 5.4530 -> [23.4175, 34.3235]
        # EDO: 14.80 +- 4.7610 -> [10.0390, 19.5610]
        # L_min = 23.4175 - 19.5610 = 3.8565 >= 1.0 -> No cut needed
        self.assertFalse(joint_normal.coherence_constraint_applied)
        self.assertAlmostEqual(joint_normal.area, 103.8447, places=2)
        self.assertGreaterEqual(joint_normal.min_implied_luteal, 1.0)

        # Case B: Extreme delayed EDO and short cycle triggering 09C clipping
        # E.g. Short cycle = 24d, Delayed EDO = 21d
        extreme_history = UserCycleHistory(
            cycles=[
                CycleRecord(cycle_number=1, cycle_length=24.0, ovulation_day=20.0),
                CycleRecord(cycle_number=2, cycle_length=24.0, ovulation_day=21.0),
                CycleRecord(cycle_number=3, cycle_length=24.0, ovulation_day=20.0),
                CycleRecord(cycle_number=4, cycle_length=24.0, ovulation_day=21.0),
            ]
        )
        joint_extreme = predict_joint(extreme_history, confidence_level=0.90)
        # Cycle point ~ 24.84d -> c_lower ~ 19.39d
        # EDO point = 20.5d -> e_upper ~ 25.26d
        # L_min = 19.39 - 25.26 = -5.87d < 1.0d -> Coherence cut applied!
        self.assertTrue(joint_extreme.coherence_constraint_applied)
        self.assertLess(joint_extreme.area, 103.85)  # Cut area subtracted
        self.assertEqual(joint_extreme.min_implied_luteal, 1.0)  # Bound clamped to 1.0

    # ──────────────────────────────────────────────────────────────────────────
    # Test 11: Provenance metadata
    # ──────────────────────────────────────────────────────────────────────────
    def test_11_provenance_metadata(self):
        result = generate_prediction(self.mature_history, confidence_level=0.90)

        # Check version traceability
        self.assertEqual(result.cycle_length.model_version, "luna-cycle-04BA")
        self.assertEqual(result.cycle_length.calibration_version, "luna-cycle-conformal-05B")
        self.assertEqual(result.ovulation_day.model_version, "luna-edo-histmean-06")
        self.assertEqual(result.ovulation_day.calibration_version, "luna-edo-conformal-07B")
        self.assertEqual(result.joint_prediction.model_version, "luna-joint-conformal-09B")
        self.assertEqual(result.joint_prediction.calibration_version, "luna-coherence-constrained-09C")

        # Check metadata attributes
        meta = result.metadata
        self.assertIn("luna-cycle-04BA", meta.model_version)
        self.assertIn("luna-cycle-conformal-05B", meta.calibration_version)
        self.assertIsInstance(meta.prediction_timestamp, str)
        self.assertIn("Statistical prediction interval", meta.disclaimer)


if __name__ == "__main__":
    unittest.main()
