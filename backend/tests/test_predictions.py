"""
LUNA Backend FastAPI Integration Tests
======================================
Integration test suite for the LUNA prediction endpoints and health check.
Covers:
  - Test 1: GET /health returns HTTP 200 and {"status": "ok"}.
  - Test 2: Valid prediction request returns HTTP 200.
  - Test 3: Cold-start request (n=0) returns frozen fallback behavior.
  - Test 4: Mature history request (n>=4) returns personalized prediction.
  - Test 5: Unsupported confidence level returns HTTP 422.
  - Test 6: Malformed cycle history returns HTTP 422.
  - Test 7: Duplicate cycle numbers return controlled validation error.
  - Test 8: Prediction response contains cycle, EDO, joint prediction, and metadata.
  - Test 9: Model provenance is preserved through the API.
  - Test 10: The API does not mutate the supplied history.
"""

import copy
import unittest
from fastapi.testclient import TestClient

from backend.app.main import app


class TestLunaBackendEndpoints(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app, raise_server_exceptions=False)

    def setUp(self):
        # Mature user payload fixture: 5 completed cycles
        self.mature_payload = {
            "cycles": [
                {"cycle_number": 1, "cycle_length": 28.0, "ovulation_day": 14.0, "menses_length": 5.0, "start_date": "2026-01-01"},
                {"cycle_number": 2, "cycle_length": 29.0, "ovulation_day": 15.0, "menses_length": 5.0, "start_date": "2026-01-29"},
                {"cycle_number": 3, "cycle_length": 30.0, "ovulation_day": 16.0, "menses_length": 6.0, "start_date": "2026-02-27"},
                {"cycle_number": 4, "cycle_length": 28.0, "ovulation_day": 14.0, "menses_length": 5.0, "start_date": "2026-03-29"},
                {"cycle_number": 5, "cycle_length": 29.0, "ovulation_day": 15.0, "menses_length": 5.0, "start_date": "2026-04-26"},
            ],
            "confidence_level": 0.90,
        }

        # Cold-start payload fixture (n=0)
        self.cold_start_payload = {
            "cycles": [],
            "confidence_level": 0.90,
        }

    # ──────────────────────────────────────────────────────────────────────────
    # Test 1: GET /health returns HTTP 200
    # ──────────────────────────────────────────────────────────────────────────
    def test_01_health_check(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    # ──────────────────────────────────────────────────────────────────────────
    # Test 2: Valid prediction request returns HTTP 200
    # ──────────────────────────────────────────────────────────────────────────
    def test_02_valid_prediction_request(self):
        response = self.client.post("/api/v1/predictions", json=self.mature_payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("cycle_length", data)
        self.assertIn("ovulation_day", data)
        self.assertIn("joint_prediction", data)
        self.assertIn("metadata", data)

    # ──────────────────────────────────────────────────────────────────────────
    # Test 3: Cold-start request returns frozen fallback behavior
    # ──────────────────────────────────────────────────────────────────────────
    def test_03_cold_start_request(self):
        response = self.client.post("/api/v1/predictions", json=self.cold_start_payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()

        # Must fall back to population centers: mu_c = 29.2456d, mu_e = 15.8711d
        self.assertAlmostEqual(data["cycle_length"]["point"], 29.2456, places=3)
        self.assertAlmostEqual(data["ovulation_day"]["point"], 15.8711, places=3)
        self.assertTrue(data["ovulation_day"]["is_fallback"])

        # Metadata must denote cold start
        self.assertTrue(data["metadata"]["is_cold_start"])
        self.assertEqual(data["metadata"]["history_count"], 0)
        self.assertEqual(data["metadata"]["edo_history_count"], 0)
        self.assertEqual(data["metadata"]["maturity_level"], "t=1")

    # ──────────────────────────────────────────────────────────────────────────
    # Test 4: Mature history request returns personalized prediction
    # ──────────────────────────────────────────────────────────────────────────
    def test_04_mature_history_personalized_prediction(self):
        response = self.client.post("/api/v1/predictions", json=self.mature_payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()

        # 5 cycles: historical mean = 28.8d, population mean = 29.2456d
        # Expected point ~= 28.8705d
        self.assertAlmostEqual(data["cycle_length"]["point"], 28.8705, places=3)
        self.assertEqual(data["cycle_length"]["maturity_tier"], "t>=4")
        self.assertFalse(data["ovulation_day"]["is_fallback"])
        self.assertAlmostEqual(data["ovulation_day"]["point"], 14.8, places=3)

        self.assertFalse(data["metadata"]["is_cold_start"])
        self.assertEqual(data["metadata"]["history_count"], 5)
        self.assertEqual(data["metadata"]["maturity_level"], "t>=4")

    # ──────────────────────────────────────────────────────────────────────────
    # Test 5: Unsupported confidence level returns HTTP 422
    # ──────────────────────────────────────────────────────────────────────────
    def test_05_unsupported_confidence_level(self):
        invalid_levels = [0.85, 0.87, 0.99, 0.50, 1.00]
        for lvl in invalid_levels:
            payload = copy.deepcopy(self.mature_payload)
            payload["confidence_level"] = lvl
            response = self.client.post("/api/v1/predictions", json=payload)
            self.assertEqual(
                response.status_code,
                422,
                f"Expected HTTP 422 for unsupported confidence level {lvl}, got {response.status_code}",
            )

    # ──────────────────────────────────────────────────────────────────────────
    # Test 6: Malformed cycle history returns HTTP 422
    # ──────────────────────────────────────────────────────────────────────────
    def test_06_malformed_cycle_history(self):
        # Case A: Unsupported short cycle (< 14 days)
        payload_short = {
            "cycles": [{"cycle_number": 1, "cycle_length": 10.0}],
            "confidence_level": 0.90,
        }
        res_short = self.client.post("/api/v1/predictions", json=payload_short)
        self.assertEqual(res_short.status_code, 422)

        # Case B: Unsupported long cycle (> 70 days)
        payload_long = {
            "cycles": [{"cycle_number": 1, "cycle_length": 85.0}],
            "confidence_level": 0.90,
        }
        res_long = self.client.post("/api/v1/predictions", json=payload_long)
        self.assertEqual(res_long.status_code, 422)

        # Case C: Ovulation day exceeding cycle length
        payload_ov_exceed = {
            "cycles": [{"cycle_number": 1, "cycle_length": 28.0, "ovulation_day": 30.0}],
            "confidence_level": 0.90,
        }
        res_ov = self.client.post("/api/v1/predictions", json=payload_ov_exceed)
        self.assertEqual(res_ov.status_code, 422)

    # ──────────────────────────────────────────────────────────────────────────
    # Test 7: Duplicate cycle numbers return controlled validation error
    # ──────────────────────────────────────────────────────────────────────────
    def test_07_duplicate_cycle_numbers(self):
        payload_dup = {
            "cycles": [
                {"cycle_number": 1, "cycle_length": 28.0},
                {"cycle_number": 2, "cycle_length": 29.0},
                {"cycle_number": 2, "cycle_length": 28.0},  # Duplicate cycle_number=2
            ],
            "confidence_level": 0.90,
        }
        response = self.client.post("/api/v1/predictions", json=payload_dup)
        self.assertEqual(response.status_code, 422)
        body = response.json()
        self.assertIn("detail", body)
        self.assertIn("Duplicate cycle observation", body["detail"])

    # ──────────────────────────────────────────────────────────────────────────
    # Test 8: Prediction response contains cycle, EDO, joint prediction, metadata
    # ──────────────────────────────────────────────────────────────────────────
    def test_08_prediction_response_structure(self):
        response = self.client.post("/api/v1/predictions", json=self.mature_payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()

        # Cycle prediction fields
        cycle = data["cycle_length"]
        for key in ["point", "lower", "upper", "width", "confidence_level", "maturity_tier"]:
            self.assertIn(key, cycle)
        self.assertLessEqual(cycle["lower"], cycle["point"])
        self.assertLessEqual(cycle["point"], cycle["upper"])

        # EDO prediction fields
        edo = data["ovulation_day"]
        for key in ["point", "lower", "upper", "width", "confidence_level", "is_fallback", "maturity_tier"]:
            self.assertIn(key, edo)
        self.assertLessEqual(edo["lower"], edo["point"])
        self.assertLessEqual(edo["point"], edo["upper"])

        # Joint prediction fields
        joint = data["joint_prediction"]
        for key in ["cycle_lower", "cycle_upper", "ovulation_lower", "ovulation_upper", "area", "coherence_constraint_applied"]:
            self.assertIn(key, joint)
        self.assertLessEqual(joint["cycle_lower"], joint["cycle_upper"])
        self.assertLessEqual(joint["ovulation_lower"], joint["ovulation_upper"])

        # Metadata fields
        meta = data["metadata"]
        for key in ["model_version", "calibration_version", "maturity_level", "history_count", "prediction_timestamp", "disclaimer"]:
            self.assertIn(key, meta)
        self.assertIn("Statistical prediction interval", meta["disclaimer"])

    # ──────────────────────────────────────────────────────────────────────────
    # Test 9: Model provenance is preserved through the API
    # ──────────────────────────────────────────────────────────────────────────
    def test_09_model_provenance_preserved(self):
        response = self.client.post("/api/v1/predictions", json=self.mature_payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()

        self.assertEqual(data["cycle_length"]["model_version"], "luna-cycle-04BA")
        self.assertEqual(data["cycle_length"]["calibration_version"], "luna-cycle-conformal-05B")
        self.assertEqual(data["ovulation_day"]["model_version"], "luna-edo-histmean-06")
        self.assertEqual(data["ovulation_day"]["calibration_version"], "luna-edo-conformal-07B")
        self.assertEqual(data["joint_prediction"]["model_version"], "luna-joint-conformal-09B")
        self.assertEqual(data["joint_prediction"]["calibration_version"], "luna-coherence-constrained-09C")

        self.assertIn("luna-cycle-04BA", data["metadata"]["model_version"])
        self.assertIn("luna-cycle-conformal-05B", data["metadata"]["calibration_version"])

    # ──────────────────────────────────────────────────────────────────────────
    # Test 10: The API does not mutate the supplied history
    # ──────────────────────────────────────────────────────────────────────────
    def test_10_api_does_not_mutate_history(self):
        payload_copy = copy.deepcopy(self.mature_payload)
        response = self.client.post("/api/v1/predictions", json=self.mature_payload)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.mature_payload, payload_copy)


if __name__ == "__main__":
    unittest.main()
