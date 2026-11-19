"""
LUNA Backend Phase 8 Prediction Feedback Integration Tests
==========================================================
Comprehensive tests covering retrospective actual outcome recording,
signed error calculation, absolute error calculation, conformal interval inclusion,
authenticated ownership enforcement, duplicate feedback rejection (409),
and prediction reproducibility (no re-inference).
"""

import uuid
import unittest
from unittest.mock import patch
from datetime import datetime, timezone
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.main import app
from backend.app.config import settings
from backend.app.db.database import get_db, get_engine, get_session_factory
from backend.app.db.models import User, Cycle, Prediction, PredictionFeedback
from backend.app.core.security import create_access_token
from backend.tests.db_guard import validate_test_database_url, truncate_test_tables


class TestLunaFeedbackPhase8(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        validate_test_database_url(settings.TEST_DATABASE_URL)
        cls.SessionFactory = get_session_factory(settings.TEST_DATABASE_URL)
        cls.engine = cls.SessionFactory.kw["bind"]

        def _get_test_db():
            session = cls.SessionFactory()
            try:
                yield session
            finally:
                session.close()

        app.dependency_overrides[get_db] = _get_test_db
        cls.client = TestClient(app, raise_server_exceptions=False)

    @classmethod
    def tearDownClass(cls):
        app.dependency_overrides.clear()
        if hasattr(cls, "engine") and cls.engine:
            cls.engine.dispose()
        if hasattr(cls, "SessionFactory") and hasattr(cls.SessionFactory, "kw"):
            sf_bind = cls.SessionFactory.kw.get("bind")
            if sf_bind and sf_bind is not cls.engine:
                sf_bind.dispose()

    def setUp(self):
        self.session: Session = self.SessionFactory()
        truncate_test_tables(self.session)

        # Primary user
        self.user_a = User(email="feedback_a@example.com")
        # Secondary user for cross-user tests
        self.user_b = User(email="feedback_b@example.com")
        self.session.add_all([self.user_a, self.user_b])
        self.session.commit()

        self.token_a = create_access_token(self.user_a.id)
        self.token_b = create_access_token(self.user_b.id)
        self.headers_a = {"Authorization": f"Bearer {self.token_a}"}
        self.headers_b = {"Authorization": f"Bearer {self.token_b}"}

        # Create a saved prediction for user A: cycle point=28.5 (25.0 to 32.0), ov point=14.5 (12.0 to 17.0)
        self.pred_a = Prediction(
            id=uuid.uuid4(),
            user_id=self.user_a.id,
            cycle_point=28.5,
            cycle_lower=25.0,
            cycle_upper=32.0,
            cycle_width=7.0,
            cycle_confidence_level=0.90,
            cycle_maturity_tier="t>=4",
            ovulation_point=14.5,
            ovulation_lower=12.0,
            ovulation_upper=17.0,
            ovulation_width=5.0,
            ovulation_confidence_level=0.90,
            ovulation_is_fallback=False,
            ovulation_maturity_tier="t>=4",
            joint_cycle_lower=25.0,
            joint_cycle_upper=32.0,
            joint_ovulation_lower=12.0,
            joint_ovulation_upper=17.0,
            joint_area=35.0,
            joint_min_implied_luteal=8.0,
            coherence_constraint_applied=True,
            joint_confidence_level=0.90,
            model_version="test-model",
            calibration_version="test-calib",
            history_count=4,
            edo_history_count=4,
            is_cold_start=False,
            disclaimer="Test disclaimer",
            prediction_timestamp=datetime.now(timezone.utc),
        )
        self.session.add(self.pred_a)
        self.session.commit()

    def tearDown(self):
        self.session.rollback()
        self.session.close()

    def test_01_record_feedback_cycle_length_only(self):
        """Record outcome with actual cycle length inside interval, no ovulation logged."""
        payload = {
            "actual_cycle_length": 29.0,
            "notes": "Regular cycle.",
        }
        res = self.client.post(
            f"/api/v1/predictions/{self.pred_a.id}/feedback",
            json=payload,
            headers=self.headers_a,
        )
        self.assertEqual(res.status_code, 201)
        data = res.json()
        self.assertEqual(data["prediction_id"], str(self.pred_a.id))
        self.assertEqual(data["actual_cycle_length"], 29.0)
        self.assertIsNone(data["actual_ovulation_day"])
        # cycle_length_error = 29.0 - 28.5 = 0.5
        self.assertAlmostEqual(data["cycle_length_error"], 0.5, places=3)
        self.assertAlmostEqual(data["cycle_absolute_error"], 0.5, places=3)
        self.assertTrue(data["cycle_interval_contains_actual"])
        self.assertIsNone(data["ovulation_day_error"])
        self.assertIsNone(data["ovulation_absolute_error"])
        self.assertIsNone(data["ovulation_interval_contains_actual"])

    def test_02_record_feedback_cycle_and_ovulation(self):
        """Record outcome with both cycle length and ovulation day."""
        payload = {
            "actual_cycle_length": 27.5,
            "actual_ovulation_day": 14.0,
            "notes": "Luteal phase 13.5 days.",
        }
        res = self.client.post(
            f"/api/v1/predictions/{self.pred_a.id}/feedback",
            json=payload,
            headers=self.headers_a,
        )
        self.assertEqual(res.status_code, 201)
        data = res.json()
        # cycle_length_error = 27.5 - 28.5 = -1.0
        self.assertAlmostEqual(data["cycle_length_error"], -1.0, places=3)
        self.assertAlmostEqual(data["cycle_absolute_error"], 1.0, places=3)
        self.assertTrue(data["cycle_interval_contains_actual"])
        # ovulation_day_error = 14.0 - 14.5 = -0.5
        self.assertAlmostEqual(data["ovulation_day_error"], -0.5, places=3)
        self.assertAlmostEqual(data["ovulation_absolute_error"], 0.5, places=3)
        self.assertTrue(data["ovulation_interval_contains_actual"])

    def test_03_interval_outside_coverage(self):
        """Record outcome outside prediction interval; verify interval coverage flags False."""
        payload = {
            "actual_cycle_length": 35.0,  # upper bound is 32.0
            "actual_ovulation_day": 18.0,  # upper bound is 17.0
        }
        res = self.client.post(
            f"/api/v1/predictions/{self.pred_a.id}/feedback",
            json=payload,
            headers=self.headers_a,
        )
        self.assertEqual(res.status_code, 201)
        data = res.json()
        self.assertFalse(data["cycle_interval_contains_actual"])
        self.assertFalse(data["ovulation_interval_contains_actual"])
        self.assertAlmostEqual(data["cycle_length_error"], 6.5, places=3)
        self.assertAlmostEqual(data["cycle_absolute_error"], 6.5, places=3)
        self.assertAlmostEqual(data["ovulation_length_error"] if "ovulation_length_error" in data else data["ovulation_day_error"], 3.5, places=3)

    def test_04_duplicate_feedback_rejected(self):
        """Second feedback attempt for the same prediction returns 409 Conflict."""
        payload = {"actual_cycle_length": 28.0}
        res1 = self.client.post(
            f"/api/v1/predictions/{self.pred_a.id}/feedback",
            json=payload,
            headers=self.headers_a,
        )
        self.assertEqual(res1.status_code, 201)

        res2 = self.client.post(
            f"/api/v1/predictions/{self.pred_a.id}/feedback",
            json=payload,
            headers=self.headers_a,
        )
        self.assertEqual(res2.status_code, 409)
        self.assertIn("already been recorded", res2.json()["detail"])

    def test_05_cross_user_feedback_submission_forbidden(self):
        """User B cannot submit feedback for User A's prediction (403 Forbidden)."""
        payload = {"actual_cycle_length": 28.0}
        res = self.client.post(
            f"/api/v1/predictions/{self.pred_a.id}/feedback",
            json=payload,
            headers=self.headers_b,
        )
        self.assertEqual(res.status_code, 403)
        self.assertIn("Access denied", res.json()["detail"])

    def test_06_retrieve_feedback(self):
        """GET feedback for prediction returns recorded evaluation."""
        payload = {"actual_cycle_length": 28.0, "actual_ovulation_day": 14.0}
        self.client.post(
            f"/api/v1/predictions/{self.pred_a.id}/feedback",
            json=payload,
            headers=self.headers_a,
        )

        res = self.client.get(
            f"/api/v1/predictions/{self.pred_a.id}/feedback",
            headers=self.headers_a,
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["prediction_id"], str(self.pred_a.id))
        self.assertEqual(data["actual_cycle_length"], 28.0)

    def test_07_cross_user_feedback_retrieval_forbidden(self):
        """User B cannot retrieve User A's prediction feedback (403 Forbidden)."""
        payload = {"actual_cycle_length": 28.0}
        self.client.post(
            f"/api/v1/predictions/{self.pred_a.id}/feedback",
            json=payload,
            headers=self.headers_a,
        )

        res = self.client.get(
            f"/api/v1/predictions/{self.pred_a.id}/feedback",
            headers=self.headers_b,
        )
        self.assertEqual(res.status_code, 403)

    def test_08_feedback_not_found(self):
        """GET feedback for prediction without feedback returns 404."""
        res = self.client.get(
            f"/api/v1/predictions/{self.pred_a.id}/feedback",
            headers=self.headers_a,
        )
        self.assertEqual(res.status_code, 404)

    def test_09_validation_bounds(self):
        """Cycle length < 14 or > 70, or ovulation >= cycle length rejected with 422."""
        # Cycle length too short
        res1 = self.client.post(
            f"/api/v1/predictions/{self.pred_a.id}/feedback",
            json={"actual_cycle_length": 12.0},
            headers=self.headers_a,
        )
        self.assertEqual(res1.status_code, 422)

        # Ovulation exceeds cycle length
        res2 = self.client.post(
            f"/api/v1/predictions/{self.pred_a.id}/feedback",
            json={"actual_cycle_length": 28.0, "actual_ovulation_day": 28.0},
            headers=self.headers_a,
        )
        self.assertEqual(res2.status_code, 422)

    def test_10_prediction_includes_feedback_when_retrieved(self):
        """When prediction is fetched via GET /predictions/{user_id}/{id}, feedback is attached."""
        payload = {"actual_cycle_length": 28.0}
        self.client.post(
            f"/api/v1/predictions/{self.pred_a.id}/feedback",
            json=payload,
            headers=self.headers_a,
        )

        res = self.client.get(
            f"/api/v1/predictions/{self.user_a.id}/{self.pred_a.id}",
            headers=self.headers_a,
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIsNotNone(data["feedback"])
        self.assertEqual(data["feedback"]["actual_cycle_length"], 28.0)

    def test_11_reproducibility_no_inference_rerun(self):
        """Feedback submission and retrieval must NEVER call ML inference."""
        with patch("ml.inference.generate_prediction") as mock_predict:
            payload = {"actual_cycle_length": 28.0}
            res = self.client.post(
                f"/api/v1/predictions/{self.pred_a.id}/feedback",
                json=payload,
                headers=self.headers_a,
            )
            self.assertEqual(res.status_code, 201)
            mock_predict.assert_not_called()

            res_get = self.client.get(
                f"/api/v1/predictions/{self.pred_a.id}/feedback",
                headers=self.headers_a,
            )
            self.assertEqual(res_get.status_code, 200)
            mock_predict.assert_not_called()


if __name__ == "__main__":
    unittest.main()
