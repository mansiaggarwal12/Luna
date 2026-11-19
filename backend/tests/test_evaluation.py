"""
LUNA Backend Phase 9 Evaluation Integration Tests
=================================================
Comprehensive integration tests covering server-side read-only evaluation aggregation,
MAE, RMSE, directional error, median absolute error, empirical coverage,
nominal confidence level grouping, missing ovulation handling, subgroup stratification,
cross-user authorization enforcement (403), and zero ML inference execution.
"""

import uuid
import unittest
import math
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


class TestLunaEvaluationPhase9(unittest.TestCase):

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
        self.user_a = User(email="eval_a@example.com")
        # Secondary user for cross-user tests
        self.user_b = User(email="eval_b@example.com")
        self.session.add_all([self.user_a, self.user_b])
        self.session.commit()

        self.token_a = create_access_token(self.user_a.id)
        self.token_b = create_access_token(self.user_b.id)
        self.headers_a = {"Authorization": f"Bearer {self.token_a}"}
        self.headers_b = {"Authorization": f"Bearer {self.token_b}"}

    def tearDown(self):
        self.session.rollback()
        self.session.close()

    def _create_prediction(self, user_id, cycle_point, lower, upper, ov_point=None, ov_lower=None, ov_upper=None, conf=0.90, tier="t>=4"):
        pred = Prediction(
            id=uuid.uuid4(),
            user_id=user_id,
            cycle_point=cycle_point,
            cycle_lower=lower,
            cycle_upper=upper,
            cycle_width=upper - lower,
            cycle_confidence_level=conf,
            cycle_maturity_tier=tier,
            ovulation_point=ov_point or 14.0,
            ovulation_lower=ov_lower or 11.0,
            ovulation_upper=ov_upper or 17.0,
            ovulation_width=(ov_upper or 17.0) - (ov_lower or 11.0),
            ovulation_confidence_level=conf,
            ovulation_is_fallback=False,
            ovulation_maturity_tier=tier,
            joint_cycle_lower=lower,
            joint_cycle_upper=upper,
            joint_ovulation_lower=ov_lower or 11.0,
            joint_ovulation_upper=ov_upper or 17.0,
            joint_area=50.0,
            joint_min_implied_luteal=8.0,
            coherence_constraint_applied=True,
            joint_confidence_level=conf,
            model_version="test-model",
            calibration_version="test-calib",
            history_count=4,
            edo_history_count=4,
            is_cold_start=tier == "cold_start",
            disclaimer="Test disclaimer",
            prediction_timestamp=datetime.now(timezone.utc),
        )
        self.session.add(pred)
        self.session.commit()
        return pred

    def _create_feedback(self, pred_id, actual_cycle, actual_ov=None):
        pred = self.session.get(Prediction, pred_id)
        c_err = actual_cycle - pred.cycle_point
        ov_err = (actual_ov - pred.ovulation_point) if (actual_ov is not None and pred.ovulation_point is not None) else None

        fb = PredictionFeedback(
            id=uuid.uuid4(),
            prediction_id=pred_id,
            actual_cycle_length=actual_cycle,
            actual_ovulation_day=actual_ov,
            cycle_length_error=c_err,
            ovulation_day_error=ov_err,
            metadata_json={
                "cycle_absolute_error": abs(c_err),
                "cycle_interval_contains_actual": pred.cycle_lower <= actual_cycle <= pred.cycle_upper,
            },
        )
        self.session.add(fb)
        self.session.commit()
        return fb

    def test_01_empty_evaluation_dashboard(self):
        """User with no predictions or feedback receives valid empty response."""
        res = self.client.get(f"/api/v1/evaluation/{self.user_a.id}", headers=self.headers_a)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["summary"]["total_predictions"], 0)
        self.assertEqual(data["summary"]["evaluated_predictions"], 0)
        self.assertEqual(data["cycle_metrics"]["evaluated_count"], 0)
        self.assertIsNone(data["cycle_metrics"]["mae"])
        self.assertEqual(data["ovulation_metrics"]["evaluated_count"], 0)
        self.assertEqual(data["confidence_coverage"], [])
        self.assertEqual(data["subgroups"], [])
        self.assertEqual(data["data_points"], [])

    def test_02_evaluation_with_predictions_but_no_feedback(self):
        """User with un-evaluated predictions receives total_predictions > 0 but evaluated = 0."""
        self._create_prediction(self.user_a.id, cycle_point=28.0, lower=24.0, upper=32.0)
        self._create_prediction(self.user_a.id, cycle_point=29.0, lower=25.0, upper=33.0)

        res = self.client.get(f"/api/v1/evaluation/{self.user_a.id}", headers=self.headers_a)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["summary"]["total_predictions"], 2)
        self.assertEqual(data["summary"]["evaluated_predictions"], 0)
        self.assertEqual(data["cycle_metrics"]["evaluated_count"], 0)
        self.assertIsNone(data["cycle_metrics"]["mae"])

    def test_03_exact_metric_calculations(self):
        """Verify exact mathematical values: MAE, RMSE, signed error, median absolute error, coverage."""
        # Pred 1: pred=28.0 [25.0, 31.0], actual=29.0 (err = +1.0, inside)
        # Ov 1: pred=14.0 [12.0, 16.0], actual=15.0 (err = +1.0, inside)
        p1 = self._create_prediction(self.user_a.id, cycle_point=28.0, lower=25.0, upper=31.0, ov_point=14.0, ov_lower=12.0, ov_upper=16.0, conf=0.90)
        self._create_feedback(p1.id, actual_cycle=29.0, actual_ov=15.0)

        # Pred 2: pred=30.0 [26.0, 34.0], actual=28.0 (err = -2.0, inside)
        # Ov 2: pred=15.0 [13.0, 17.0], actual=13.0 (err = -2.0, inside)
        p2 = self._create_prediction(self.user_a.id, cycle_point=30.0, lower=26.0, upper=34.0, ov_point=15.0, ov_lower=13.0, ov_upper=17.0, conf=0.90)
        self._create_feedback(p2.id, actual_cycle=28.0, actual_ov=13.0)

        # Pred 3: pred=27.0 [24.0, 30.0], actual=33.0 (err = +6.0, outside)
        # Ov 3: None (missing actual ovulation)
        p3 = self._create_prediction(self.user_a.id, cycle_point=27.0, lower=24.0, upper=30.0, ov_point=14.0, conf=0.90)
        self._create_feedback(p3.id, actual_cycle=33.0, actual_ov=None)

        res = self.client.get(f"/api/v1/evaluation/{self.user_a.id}", headers=self.headers_a)
        self.assertEqual(res.status_code, 200)
        data = res.json()

        # Summary
        self.assertEqual(data["summary"]["total_predictions"], 3)
        self.assertEqual(data["summary"]["evaluated_predictions"], 3)
        self.assertEqual(data["summary"]["cycle_evaluated_count"], 3)
        self.assertEqual(data["summary"]["ovulation_evaluated_count"], 2)

        # Cycle Metrics: errors = [+1.0, -2.0, +6.0]
        # abs_errors = [1.0, 2.0, 6.0]
        # MAE = (1 + 2 + 6) / 3 = 3.0
        # RMSE = sqrt((1 + 4 + 36) / 3) = sqrt(41/3) = sqrt(13.6667) = 3.6968
        # mean_signed_error = (1 - 2 + 6) / 3 = 5/3 = 1.6667
        # median_abs_error = median([1.0, 2.0, 6.0]) = 2.0
        # coverage = 2/3 = 0.6667 (p1 and p2 inside, p3 outside)
        cm = data["cycle_metrics"]
        self.assertEqual(cm["evaluated_count"], 3)
        self.assertAlmostEqual(cm["mae"], 3.0, places=3)
        self.assertAlmostEqual(cm["rmse"], math.sqrt(41 / 3), places=3)
        self.assertAlmostEqual(cm["mean_signed_error"], 5 / 3, places=3)
        self.assertAlmostEqual(cm["median_absolute_error"], 2.0, places=3)
        self.assertAlmostEqual(cm["empirical_coverage"], 2 / 3, places=3)

        # Ovulation Metrics: evaluated = 2 (p1 and p2 only)
        # errors = [+1.0, -2.0], abs_errors = [1.0, 2.0]
        # MAE = 1.5, RMSE = sqrt(5/2) = 1.5811
        # mean_signed_error = -0.5
        # coverage = 2/2 = 1.0
        om = data["ovulation_metrics"]
        self.assertEqual(om["evaluated_count"], 2)
        self.assertAlmostEqual(om["mae"], 1.5, places=3)
        self.assertAlmostEqual(om["rmse"], math.sqrt(2.5), places=3)
        self.assertAlmostEqual(om["mean_signed_error"], -0.5, places=3)
        self.assertAlmostEqual(om["empirical_coverage"], 1.0, places=3)

    def test_04_confidence_level_grouping(self):
        """Verify empirical coverage is grouped by nominal confidence level without pooling."""
        # 2 predictions at 0.90
        p1 = self._create_prediction(self.user_a.id, cycle_point=28.0, lower=25.0, upper=31.0, conf=0.90)
        self._create_feedback(p1.id, actual_cycle=29.0)
        p2 = self._create_prediction(self.user_a.id, cycle_point=28.0, lower=25.0, upper=31.0, conf=0.90)
        self._create_feedback(p2.id, actual_cycle=35.0)  # outside

        # 1 prediction at 0.95
        p3 = self._create_prediction(self.user_a.id, cycle_point=28.0, lower=23.0, upper=33.0, conf=0.95)
        self._create_feedback(p3.id, actual_cycle=30.0)  # inside

        res = self.client.get(f"/api/v1/evaluation/{self.user_a.id}", headers=self.headers_a)
        self.assertEqual(res.status_code, 200)
        data = res.json()

        cov_list = data["confidence_coverage"]
        self.assertEqual(len(cov_list), 2)
        self.assertEqual(cov_list[0]["confidence_level"], 0.90)
        self.assertEqual(cov_list[0]["evaluated_count"], 2)
        self.assertAlmostEqual(cov_list[0]["empirical_coverage"], 0.50, places=2)

        self.assertEqual(cov_list[1]["confidence_level"], 0.95)
        self.assertEqual(cov_list[1]["evaluated_count"], 1)
        self.assertAlmostEqual(cov_list[1]["empirical_coverage"], 1.0, places=2)

    def test_05_subgroup_stratification_and_small_sample(self):
        """Verify subgroups reflect maturity tiers and flag is_small_sample when n < 3."""
        p1 = self._create_prediction(self.user_a.id, cycle_point=28.0, lower=24.0, upper=32.0, tier="t=1")
        self._create_feedback(p1.id, actual_cycle=29.0)

        p2 = self._create_prediction(self.user_a.id, cycle_point=28.0, lower=24.0, upper=32.0, tier="t>=4")
        self._create_feedback(p2.id, actual_cycle=28.5)
        p3 = self._create_prediction(self.user_a.id, cycle_point=28.0, lower=24.0, upper=32.0, tier="t>=4")
        self._create_feedback(p3.id, actual_cycle=28.2)
        p4 = self._create_prediction(self.user_a.id, cycle_point=28.0, lower=24.0, upper=32.0, tier="t>=4")
        self._create_feedback(p4.id, actual_cycle=28.1)

        res = self.client.get(f"/api/v1/evaluation/{self.user_a.id}", headers=self.headers_a)
        self.assertEqual(res.status_code, 200)
        data = res.json()

        subgroups = {s["subgroup_name"]: s for s in data["subgroups"]}
        self.assertIn("t=1", subgroups)
        self.assertEqual(subgroups["t=1"]["sample_size"], 1)
        self.assertTrue(subgroups["t=1"]["is_small_sample"])

        self.assertIn("t>=4", subgroups)
        self.assertEqual(subgroups["t>=4"]["sample_size"], 3)
        self.assertFalse(subgroups["t>=4"]["is_small_sample"])

    def test_06_cross_user_evaluation_access_forbidden(self):
        """User B cannot retrieve User A's evaluation dashboard (403 Forbidden)."""
        res = self.client.get(f"/api/v1/evaluation/{self.user_a.id}", headers=self.headers_b)
        self.assertEqual(res.status_code, 403)
        self.assertIn("Access denied", res.json()["detail"])

    def test_07_read_only_reproducibility(self):
        """Evaluation endpoint must NEVER call ML inference or mutate database rows."""
        p = self._create_prediction(self.user_a.id, cycle_point=28.0, lower=24.0, upper=32.0)
        self._create_feedback(p.id, actual_cycle=28.5)

        pred_count_before = self.session.query(Prediction).count()
        fb_count_before = self.session.query(PredictionFeedback).count()

        with patch("ml.inference.generate_prediction") as mock_predict:
            res = self.client.get(f"/api/v1/evaluation/{self.user_a.id}", headers=self.headers_a)
            self.assertEqual(res.status_code, 200)
            mock_predict.assert_not_called()

        pred_count_after = self.session.query(Prediction).count()
        fb_count_after = self.session.query(PredictionFeedback).count()

        self.assertEqual(pred_count_before, pred_count_after)
        self.assertEqual(fb_count_before, fb_count_after)

    def test_08_signed_error_convention_known_example(self):
        """
        Phase 9.1 Audit: Verify signed-error convention using simple known examples:
        - predicted = 28, actual = 30 -> signed error = +2.0 (observed higher than predicted)
        - predicted = 30, actual = 28 -> signed error = -2.0 (observed lower than predicted)
        Applies to both cycle length and ovulation day.
        """
        # Case 1: Predicted = 28, Actual = 30 -> error = +2.0
        p1 = self._create_prediction(
            self.user_a.id,
            cycle_point=28.0,
            lower=24.0,
            upper=32.0,
            ov_point=14.0,
            ov_lower=11.0,
            ov_upper=17.0,
        )
        self._create_feedback(p1.id, actual_cycle=30.0, actual_ov=16.0)

        # Case 2: Predicted = 30, Actual = 28 -> error = -2.0
        p2 = self._create_prediction(
            self.user_a.id,
            cycle_point=30.0,
            lower=26.0,
            upper=34.0,
            ov_point=16.0,
            ov_lower=13.0,
            ov_upper=19.0,
        )
        self._create_feedback(p2.id, actual_cycle=28.0, actual_ov=14.0)

        res = self.client.get(f"/api/v1/evaluation/{self.user_a.id}", headers=self.headers_a)
        self.assertEqual(res.status_code, 200)
        data = res.json()

        # Check individual data points
        dp_by_id = {dp["prediction_id"]: dp for dp in data["data_points"]}

        # Case 1: observed 30 > predicted 28 -> +2.0
        dp1 = dp_by_id[str(p1.id)]
        self.assertEqual(dp1["predicted_cycle_length"], 28.0)
        self.assertEqual(dp1["actual_cycle_length"], 30.0)
        self.assertEqual(dp1["cycle_error"], 2.0)
        self.assertEqual(dp1["cycle_absolute_error"], 2.0)
        self.assertEqual(dp1["predicted_ovulation_day"], 14.0)
        self.assertEqual(dp1["actual_ovulation_day"], 16.0)
        self.assertEqual(dp1["ovulation_error"], 2.0)
        self.assertEqual(dp1["ovulation_absolute_error"], 2.0)

        # Case 2: observed 28 < predicted 30 -> -2.0
        dp2 = dp_by_id[str(p2.id)]
        self.assertEqual(dp2["predicted_cycle_length"], 30.0)
        self.assertEqual(dp2["actual_cycle_length"], 28.0)
        self.assertEqual(dp2["cycle_error"], -2.0)
        self.assertEqual(dp2["cycle_absolute_error"], 2.0)
        self.assertEqual(dp2["predicted_ovulation_day"], 16.0)
        self.assertEqual(dp2["actual_ovulation_day"], 14.0)
        self.assertEqual(dp2["ovulation_error"], -2.0)
        self.assertEqual(dp2["ovulation_absolute_error"], 2.0)

        # Aggregated Metrics: MAE = 2.0, Mean Signed Error = 0.0 (cancels out)
        cm = data["cycle_metrics"]
        self.assertEqual(cm["evaluated_count"], 2)
        self.assertEqual(cm["mae"], 2.0)
        self.assertEqual(cm["mean_signed_error"], 0.0)
        self.assertEqual(cm["median_absolute_error"], 2.0)

        om = data["ovulation_metrics"]
        self.assertEqual(om["evaluated_count"], 2)
        self.assertEqual(om["mae"], 2.0)
        self.assertEqual(om["mean_signed_error"], 0.0)
        self.assertEqual(om["median_absolute_error"], 2.0)


if __name__ == "__main__":
    unittest.main()
