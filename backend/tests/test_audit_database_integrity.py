"""
LUNA Comprehensive Audit: Database & Migration Integrity Test Suite
==================================================================
Tests relational constraints, schema definitions, cascading deletions,
unique constraints, and transactional rollback against the isolated test database.
"""

import uuid
import unittest
from datetime import date, datetime, timezone
from sqlalchemy import inspect, select, text
from sqlalchemy.exc import IntegrityError

from backend.app.config import settings
from backend.app.db.database import get_session_factory
from backend.app.db.models import User, Cycle, Prediction, PredictionFeedback, RefreshToken
from backend.tests.db_guard import validate_test_database_url, truncate_test_tables


class TestDatabaseIntegrityAudit(unittest.TestCase):
    """Rigorous schema, relational constraint, and transaction rollback tests."""

    @classmethod
    def setUpClass(cls):
        validate_test_database_url(settings.TEST_DATABASE_URL)
        cls.SessionFactory = get_session_factory(settings.TEST_DATABASE_URL)
        cls.engine = cls.SessionFactory.kw["bind"]

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, "engine") and cls.engine:
            cls.engine.dispose()

    def setUp(self):
        self.session = self.SessionFactory()
        truncate_test_tables(self.session)

    def tearDown(self):
        if hasattr(self, "session") and self.session:
            self.session.rollback()
            self.session.close()

    def test_01_all_expected_tables_exist(self):
        """All expected production tables must exist in the schema."""
        inspector = inspect(self.engine)
        tables = set(inspector.get_table_names())
        expected_tables = {"users", "cycles", "predictions", "prediction_feedback", "refresh_tokens"}
        self.assertTrue(expected_tables.issubset(tables), f"Missing tables: {expected_tables - tables}")

    def test_02_cascade_deletion_removes_all_child_records(self):
        """Deleting a User must cascade and delete cycles, predictions, feedbacks, and tokens."""
        user = User(email="cascade_audit@example.com", password_hash="hashed_pw_dummy")
        self.session.add(user)
        self.session.commit()
        user_id = user.id

        # Add Cycle
        cycle = Cycle(user_id=user_id, cycle_number=1, cycle_length=28.0)
        self.session.add(cycle)

        # Add Prediction
        pred = Prediction(
            user_id=user_id,
            prediction_timestamp=datetime.now(timezone.utc),
            cycle_point=28.5,
            cycle_lower=24.0,
            cycle_upper=33.0,
            cycle_width=9.0,
            cycle_confidence_level=0.90,
            cycle_maturity_tier="t=1",
            ovulation_point=14.5,
            ovulation_lower=11.0,
            ovulation_upper=18.0,
            ovulation_width=7.0,
            ovulation_confidence_level=0.90,
            ovulation_is_fallback=False,
            ovulation_maturity_tier="t=1",
            joint_cycle_lower=23.5,
            joint_cycle_upper=33.5,
            joint_ovulation_lower=10.5,
            joint_ovulation_upper=18.5,
            joint_area=80.0,
            joint_min_implied_luteal=5.0,
            coherence_constraint_applied=False,
            joint_confidence_level=0.90,
            history_count=1,
            edo_history_count=1,
            is_cold_start=False,
            model_version="audit-model",
            calibration_version="audit-calib",
        )
        self.session.add(pred)
        self.session.commit()

        # Add Feedback
        fb = PredictionFeedback(
            prediction_id=pred.id,
            actual_cycle_length=29.0,
            actual_ovulation_day=14.0,
            cycle_length_error=0.5,
            ovulation_day_error=-0.5,
        )
        self.session.add(fb)

        # Add RefreshToken
        token = RefreshToken(
            user_id=user_id,
            token_hash="audit_token_hash_abc123",
            expires_at=datetime.now(timezone.utc),
        )
        self.session.add(token)
        self.session.commit()

        # Delete user
        self.session.delete(user)
        self.session.commit()

        # Verify all children are deleted
        self.assertEqual(len(self.session.scalars(select(Cycle).where(Cycle.user_id == user_id)).all()), 0)
        self.assertEqual(len(self.session.scalars(select(Prediction).where(Prediction.user_id == user_id)).all()), 0)
        self.assertEqual(len(self.session.scalars(select(PredictionFeedback).where(PredictionFeedback.prediction_id == pred.id)).all()), 0)
        self.assertEqual(len(self.session.scalars(select(RefreshToken).where(RefreshToken.user_id == user_id)).all()), 0)

    def test_03_unique_cycle_number_per_user_enforced(self):
        """Database must reject duplicate cycle numbers for the same user with IntegrityError."""
        user = User(email="unique_audit@example.com", password_hash="hashed_pw_dummy")
        self.session.add(user)
        self.session.commit()

        c1 = Cycle(user_id=user.id, cycle_number=1, cycle_length=28.0)
        self.session.add(c1)
        self.session.commit()

        c2 = Cycle(user_id=user.id, cycle_number=1, cycle_length=30.0)
        self.session.add(c2)
        with self.assertRaises(IntegrityError):
            self.session.commit()
        self.session.rollback()

    def test_04_different_users_can_share_cycle_numbers(self):
        """Two distinct users can each independently have cycle_number=1 without conflict."""
        u1 = User(email="u1_audit@example.com", password_hash="pw1")
        u2 = User(email="u2_audit@example.com", password_hash="pw2")
        self.session.add_all([u1, u2])
        self.session.commit()

        c1 = Cycle(user_id=u1.id, cycle_number=1, cycle_length=28.0)
        c2 = Cycle(user_id=u2.id, cycle_number=1, cycle_length=29.0)
        self.session.add_all([c1, c2])
        self.session.commit()

        self.assertIsNotNone(c1.id)
        self.assertIsNotNone(c2.id)

    def test_05_transaction_rollback_preserves_clean_state(self):
        """When an operation fails mid-transaction, rollback leaves no residual records."""
        initial_users_count = len(self.session.scalars(select(User)).all())

        try:
            u = User(email="rollback_audit@example.com", password_hash="valid_pw")
            self.session.add(u)
            self.session.flush()

            # Attempt invalid SQL to trigger error
            self.session.execute(text("SELECT * FROM non_existent_table_for_rollback_test"))
            self.session.commit()
        except Exception:
            self.session.rollback()

        final_users_count = len(self.session.scalars(select(User)).all())
        self.assertEqual(initial_users_count, final_users_count)


if __name__ == "__main__":
    unittest.main()
