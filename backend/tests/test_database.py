"""
LUNA Database Integration Tests
===============================
Tests PostgreSQL persistence, SQLAlchemy 2.x declarative models, constraints,
relationships, and Alembic-migrated schema on the isolated test database (luna_test).

Covers:
  - Test 1: User can be inserted.
  - Test 2: Cycle can be inserted for a user.
  - Test 3: Duplicate (user_id, cycle_number) is rejected by unique constraint.
  - Test 4: Prediction can reference a user.
  - Test 5: Prediction provenance and structured columns are persisted and queryable.
  - Test 6: Prediction feedback can reference a prediction and actual cycle.
  - Test 7: Cascade delete behavior removes associated cycles and predictions.
  - Test 8: Alembic schema inspection verifies all required tables, columns, and constraints.
"""

import uuid
import unittest
from datetime import datetime, date, timezone
from sqlalchemy import inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.config import settings
from backend.app.db.database import get_engine, get_session_factory
from backend.app.db.models import User, Cycle, Prediction, PredictionFeedback
from backend.tests.db_guard import validate_test_database_url, truncate_test_tables


class TestLunaDatabaseFoundation(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        # Validate isolated test database target
        validate_test_database_url(settings.TEST_DATABASE_URL)
        cls.SessionFactory = get_session_factory(settings.TEST_DATABASE_URL)
        cls.engine = cls.SessionFactory.kw["bind"]

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, "engine") and cls.engine:
            cls.engine.dispose()
        if hasattr(cls, "SessionFactory") and hasattr(cls.SessionFactory, "kw"):
            sf_bind = cls.SessionFactory.kw.get("bind")
            if sf_bind and sf_bind is not cls.engine:
                sf_bind.dispose()

    def setUp(self):
        self.session: Session = self.SessionFactory()
        # Clean test tables in reverse dependency order before each test strictly on luna_test
        truncate_test_tables(self.session)

    def tearDown(self):
        self.session.rollback()
        self.session.close()

    # ──────────────────────────────────────────────────────────────────────────
    # Test 1: User can be inserted
    # ──────────────────────────────────────────────────────────────────────────
    def test_01_user_insertion(self):
        user = User()
        self.session.add(user)
        self.session.commit()

        self.assertIsNotNone(user.id)
        self.assertIsInstance(user.id, uuid.UUID)
        self.assertIsNotNone(user.created_at)
        self.assertIsNotNone(user.updated_at)

        retrieved = self.session.get(User, user.id)
        self.assertEqual(retrieved.id, user.id)

    # ──────────────────────────────────────────────────────────────────────────
    # Test 2: Cycle can be inserted for a user
    # ──────────────────────────────────────────────────────────────────────────
    def test_02_cycle_insertion(self):
        user = User()
        self.session.add(user)
        self.session.commit()

        cycle = Cycle(
            user_id=user.id,
            cycle_number=1,
            cycle_length=28.5,
            ovulation_day=14.0,
            menses_length=5.0,
            start_date=date(2026, 1, 1),
        )
        self.session.add(cycle)
        self.session.commit()

        self.assertIsNotNone(cycle.id)
        self.assertEqual(cycle.user_id, user.id)
        self.assertEqual(cycle.cycle_number, 1)
        self.assertEqual(cycle.cycle_length, 28.5)
        self.assertEqual(cycle.ovulation_day, 14.0)

    # ──────────────────────────────────────────────────────────────────────────
    # Test 3: Duplicate (user_id, cycle_number) is rejected
    # ──────────────────────────────────────────────────────────────────────────
    def test_03_duplicate_cycle_rejection(self):
        user = User()
        self.session.add(user)
        self.session.commit()

        cycle_1 = Cycle(user_id=user.id, cycle_number=1, cycle_length=28.0)
        self.session.add(cycle_1)
        self.session.commit()

        # Duplicate cycle number for the same user must trigger IntegrityError
        cycle_2 = Cycle(user_id=user.id, cycle_number=1, cycle_length=29.0)
        self.session.add(cycle_2)
        with self.assertRaises(IntegrityError):
            self.session.commit()
        self.session.rollback()

    # ──────────────────────────────────────────────────────────────────────────
    # Test 4: Prediction can reference a user
    # ──────────────────────────────────────────────────────────────────────────
    def test_04_prediction_references_user(self):
        user = User()
        self.session.add(user)
        self.session.commit()

        pred = Prediction(
            user_id=user.id,
            prediction_timestamp=datetime.now(timezone.utc),
            cycle_point=28.87,
            cycle_lower=24.36,
            cycle_upper=33.38,
            cycle_width=9.01,
            cycle_confidence_level=0.90,
            cycle_maturity_tier="t>=4",
            ovulation_point=14.80,
            ovulation_lower=10.95,
            ovulation_upper=18.65,
            ovulation_width=7.71,
            ovulation_confidence_level=0.90,
            ovulation_is_fallback=False,
            ovulation_maturity_tier="t>=4",
            joint_cycle_lower=23.42,
            joint_cycle_upper=34.32,
            joint_ovulation_lower=10.04,
            joint_ovulation_upper=19.56,
            joint_area=103.84,
            joint_min_implied_luteal=3.86,
            coherence_constraint_applied=False,
            joint_confidence_level=0.90,
            model_version="luna-cycle-04BA+luna-edo-histmean-06",
            calibration_version="luna-cycle-conformal-05B+luna-edo-conformal-07B",
            history_count=5,
            edo_history_count=5,
            is_cold_start=False,
            disclaimer="Statistical prediction interval for personal tracking information only.",
        )
        self.session.add(pred)
        self.session.commit()

        self.assertIsNotNone(pred.id)
        self.assertEqual(pred.user_id, user.id)
        self.assertEqual(len(user.predictions), 1)
        self.assertEqual(user.predictions[0].id, pred.id)

    # ──────────────────────────────────────────────────────────────────────────
    # Test 5: Prediction provenance is persisted and queryable
    # ──────────────────────────────────────────────────────────────────────────
    def test_05_prediction_provenance_persisted(self):
        pred = Prediction(
            prediction_timestamp=datetime.now(timezone.utc),
            cycle_point=29.25,
            cycle_lower=23.38,
            cycle_upper=35.11,
            cycle_width=11.73,
            cycle_confidence_level=0.90,
            cycle_maturity_tier="t=1",
            ovulation_point=15.87,
            ovulation_lower=10.06,
            ovulation_upper=21.68,
            ovulation_width=11.62,
            ovulation_confidence_level=0.90,
            ovulation_is_fallback=True,
            ovulation_maturity_tier="t=1",
            joint_cycle_lower=23.80,
            joint_cycle_upper=34.70,
            joint_ovulation_lower=11.11,
            joint_ovulation_upper=20.63,
            joint_area=103.84,
            joint_min_implied_luteal=3.17,
            coherence_constraint_applied=False,
            joint_confidence_level=0.90,
            model_version="luna-cycle-04BA+luna-edo-histmean-06",
            calibration_version="luna-cycle-conformal-05B+luna-edo-conformal-07B",
            history_count=0,
            edo_history_count=0,
            is_cold_start=True,
            disclaimer="Statistical prediction interval.",
            metadata_json={"notes": "Cold start calibration baseline"},
        )
        self.session.add(pred)
        self.session.commit()

        # Query specifically by model_version and is_cold_start
        stmt = select(Prediction).where(
            Prediction.model_version.like("%04BA%"),
            Prediction.is_cold_start.is_(True),
        )
        result = self.session.scalars(stmt).first()
        self.assertIsNotNone(result)
        self.assertEqual(result.history_count, 0)
        self.assertTrue(result.ovulation_is_fallback)
        self.assertEqual(result.metadata_json.get("notes"), "Cold start calibration baseline")

    # ──────────────────────────────────────────────────────────────────────────
    # Test 6: Prediction feedback can reference a prediction
    # ──────────────────────────────────────────────────────────────────────────
    def test_06_prediction_feedback_reference(self):
        user = User()
        self.session.add(user)
        self.session.commit()

        cycle = Cycle(user_id=user.id, cycle_number=1, cycle_length=29.0, ovulation_day=15.0)
        self.session.add(cycle)

        pred = Prediction(
            user_id=user.id,
            prediction_timestamp=datetime.now(timezone.utc),
            cycle_point=28.0,
            cycle_lower=24.0,
            cycle_upper=32.0,
            cycle_width=8.0,
            cycle_confidence_level=0.90,
            cycle_maturity_tier="t=1",
            ovulation_point=14.0,
            ovulation_lower=10.0,
            ovulation_upper=18.0,
            ovulation_width=8.0,
            ovulation_confidence_level=0.90,
            ovulation_is_fallback=False,
            ovulation_maturity_tier="t=1",
            joint_cycle_lower=23.0,
            joint_cycle_upper=33.0,
            joint_ovulation_lower=10.0,
            joint_ovulation_upper=18.0,
            joint_area=80.0,
            joint_min_implied_luteal=5.0,
            coherence_constraint_applied=False,
            joint_confidence_level=0.90,
            model_version="luna-04BA",
            calibration_version="luna-05B",
            history_count=1,
            edo_history_count=1,
            is_cold_start=False,
            disclaimer="Disclaimer",
        )
        self.session.add(pred)
        self.session.commit()

        feedback = PredictionFeedback(
            prediction_id=pred.id,
            actual_cycle_id=cycle.id,
            actual_cycle_length=29.0,
            actual_ovulation_day=15.0,
            cycle_length_error=1.0,  # 29.0 - 28.0
            ovulation_day_error=1.0,  # 15.0 - 14.0
            notes="Observed cycle logged retrospectively",
        )
        self.session.add(feedback)
        self.session.commit()

        self.assertIsNotNone(feedback.id)
        self.assertEqual(feedback.prediction_id, pred.id)
        self.assertEqual(feedback.actual_cycle_id, cycle.id)
        self.assertEqual(feedback.cycle_length_error, 1.0)
        self.assertEqual(len(pred.feedbacks), 1)

    # ──────────────────────────────────────────────────────────────────────────
    # Test 7: Cascade/delete behavior works as intended
    # ──────────────────────────────────────────────────────────────────────────
    def test_07_cascade_delete_behavior(self):
        user = User()
        self.session.add(user)
        self.session.commit()

        cycle = Cycle(user_id=user.id, cycle_number=1, cycle_length=28.0)
        pred = Prediction(
            user_id=user.id,
            prediction_timestamp=datetime.now(timezone.utc),
            cycle_point=28.0,
            cycle_lower=24.0,
            cycle_upper=32.0,
            cycle_width=8.0,
            cycle_confidence_level=0.90,
            cycle_maturity_tier="t=1",
            ovulation_point=14.0,
            ovulation_lower=10.0,
            ovulation_upper=18.0,
            ovulation_width=8.0,
            ovulation_confidence_level=0.90,
            ovulation_is_fallback=False,
            ovulation_maturity_tier="t=1",
            joint_cycle_lower=23.0,
            joint_cycle_upper=33.0,
            joint_ovulation_lower=10.0,
            joint_ovulation_upper=18.0,
            joint_area=80.0,
            joint_min_implied_luteal=5.0,
            coherence_constraint_applied=False,
            joint_confidence_level=0.90,
            model_version="v1",
            calibration_version="v1",
            history_count=1,
            edo_history_count=1,
            is_cold_start=False,
            disclaimer="Disclaimer",
        )
        self.session.add_all([cycle, pred])
        self.session.commit()

        feedback = PredictionFeedback(
            prediction_id=pred.id,
            actual_cycle_id=cycle.id,
            actual_cycle_length=28.0,
        )
        self.session.add(feedback)
        self.session.commit()

        pred_id = pred.id
        cycle_id = cycle.id
        feedback_id = feedback.id

        # Deleting user must cascade delete cycles and predictions, which cascades delete feedback
        self.session.delete(user)
        self.session.commit()

        self.assertIsNone(self.session.get(User, user.id))
        self.assertIsNone(self.session.get(Cycle, cycle_id))
        self.assertIsNone(self.session.get(Prediction, pred_id))
        self.assertIsNone(self.session.get(PredictionFeedback, feedback_id))

    # ──────────────────────────────────────────────────────────────────────────
    # Test 8: Alembic-created schema matches expected tables/constraints
    # ──────────────────────────────────────────────────────────────────────────
    def test_08_schema_tables_and_constraints(self):
        inspector = inspect(self.engine)
        tables = inspector.get_table_names()

        # All 4 application tables must exist
        for expected_table in ["users", "cycles", "predictions", "prediction_feedback"]:
            self.assertIn(expected_table, tables)

        # Check unique constraint on cycles
        unique_constraints = inspector.get_unique_constraints("cycles")
        uq_names = [uq["name"] for uq in unique_constraints]
        self.assertIn("uq_cycles_user_cycle_number", uq_names)

        # Check foreign keys
        cycle_fks = inspector.get_foreign_keys("cycles")
        self.assertTrue(any(fk["referred_table"] == "users" for fk in cycle_fks))

        pred_fks = inspector.get_foreign_keys("predictions")
        self.assertTrue(any(fk["referred_table"] == "users" for fk in pred_fks))

        feedback_fks = inspector.get_foreign_keys("prediction_feedback")
        self.assertTrue(any(fk["referred_table"] == "predictions" for fk in feedback_fks))


if __name__ == "__main__":
    unittest.main()
