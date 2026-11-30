"""
LUNA Backend Phase 3 Persistence Integration Tests
==================================================
Comprehensive integration test suite verifying cycle logging, chronological retrieval,
database-backed prediction generation, transaction safety, and history immutability.
Executed against the isolated PostgreSQL test database (luna_test).

Covers:
  - Cycle API:
      1. Create valid cycle
      2. Retrieve cycles
      3. Cycles returned in cycle-number order
      4. Duplicate cycle rejected with 409
      5. Unknown user returns 404
      6. Invalid cycle data returns 422
  - Prediction Persistence:
      7. Prediction endpoint retrieves stored DB history
      8. Valid prediction generated from DB history
      9. Generated prediction is persisted in PostgreSQL
      10. Persisted prediction contains expected provenance
      11. GET prediction history returns persisted records
      12. Single prediction retrieval works
      13. Unknown prediction returns 404
      14. Cross-user prediction access does not leak data (404)
      15. Saved prediction returns persisted values without rerunning inference
  - Transaction Behavior:
      16. Failed inference does not create a Prediction row
      17. Failed prediction persistence rolls back transaction
  - Regression:
      18. Health check still returns 200
      19. Stateless in-memory prediction still works
"""

import uuid
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.main import app
from backend.app.config import settings
from backend.app.db.database import get_db, get_engine, get_session_factory
from backend.app.db.models import User, Cycle, Prediction, PredictionFeedback
from backend.app.core.security import create_access_token
from ml.validation import ValidationError
from backend.tests.db_guard import validate_test_database_url, truncate_test_tables


class TestLunaPersistencePhase3(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        validate_test_database_url(settings.TEST_DATABASE_URL)
        cls.SessionFactory = get_session_factory(settings.TEST_DATABASE_URL)
        cls.engine = cls.SessionFactory.kw["bind"]

        # Override FastAPI get_db dependency to point strictly to luna_test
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
        # Clean test tables before each test strictly on luna_test
        truncate_test_tables(self.session)

        # Create a primary test user
        self.test_user = User(email="persistence_test@example.com")
        self.session.add(self.test_user)
        self.session.commit()
        self.user_id = str(self.test_user.id)
        token = create_access_token(self.test_user.id)
        self.auth_headers = {"Authorization": f"Bearer {token}"}

    def tearDown(self):
        self.session.rollback()
        self.session.close()

    # ──────────────────────────────────────────────────────────────────────────
    # Cycle API Tests
    # ──────────────────────────────────────────────────────────────────────────
    def test_01_create_valid_cycle(self):
        payload = {
            "user_id": self.user_id,
            "cycle_number": 1,
            "cycle_length": 28.0,
            "ovulation_day": 14.0,
            "menses_length": 5.0,
            "start_date": "2026-01-01",
        }
        res = self.client.post("/api/v1/cycles", json=payload, headers=self.auth_headers)
        self.assertEqual(res.status_code, 201)
        data = res.json()
        self.assertEqual(data["user_id"], self.user_id)
        self.assertEqual(data["cycle_number"], 1)
        self.assertEqual(data["cycle_length"], 28.0)
        self.assertIsNotNone(data["id"])

    def test_02_retrieve_cycles(self):
        # Insert 2 cycles
        c1 = Cycle(user_id=self.test_user.id, cycle_number=1, cycle_length=28.0)
        c2 = Cycle(user_id=self.test_user.id, cycle_number=2, cycle_length=29.0)
        self.session.add_all([c1, c2])
        self.session.commit()

        res = self.client.get(f"/api/v1/cycles/{self.user_id}", headers=self.auth_headers)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(len(data), 2)
        self.assertEqual(data[0]["cycle_number"], 1)
        self.assertEqual(data[1]["cycle_number"], 2)

    def test_03_cycles_returned_in_chronological_order(self):
        # Insert cycles in scrambled order: cycle 3, then 1, then 2
        c3 = Cycle(user_id=self.test_user.id, cycle_number=3, cycle_length=30.0)
        c1 = Cycle(user_id=self.test_user.id, cycle_number=1, cycle_length=28.0)
        c2 = Cycle(user_id=self.test_user.id, cycle_number=2, cycle_length=29.0)
        self.session.add_all([c3, c1, c2])
        self.session.commit()

        res = self.client.get(f"/api/v1/cycles/{self.user_id}", headers=self.auth_headers)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual([c["cycle_number"] for c in data], [1, 2, 3])

    def test_04_duplicate_cycle_rejected_with_409(self):
        # Create cycle 1
        payload = {
            "user_id": self.user_id,
            "cycle_number": 1,
            "cycle_length": 28.0,
        }
        res1 = self.client.post("/api/v1/cycles", json=payload, headers=self.auth_headers)
        self.assertEqual(res1.status_code, 201)

        # Attempt duplicate cycle 1
        res2 = self.client.post("/api/v1/cycles", json=payload, headers=self.auth_headers)
        self.assertEqual(res2.status_code, 409)
        self.assertIn("already exists", res2.json()["detail"])

    def test_05_unknown_user_returns_404_or_403(self):
        non_existent_id = str(uuid.uuid4())
        payload = {
            "user_id": non_existent_id,
            "cycle_number": 1,
            "cycle_length": 28.0,
        }
        res_post = self.client.post("/api/v1/cycles", json=payload, headers=self.auth_headers)
        self.assertEqual(res_post.status_code, 403)

        res_get = self.client.get(f"/api/v1/cycles/{non_existent_id}", headers=self.auth_headers)
        self.assertEqual(res_get.status_code, 403)

    def test_06_invalid_cycle_data_returns_422(self):
        # Cycle length < 14d
        payload_short = {
            "user_id": self.user_id,
            "cycle_number": 1,
            "cycle_length": 10.0,
        }
        res = self.client.post("/api/v1/cycles", json=payload_short, headers=self.auth_headers)
        self.assertEqual(res.status_code, 422)

        # Ovulation day > cycle length
        payload_ov = {
            "user_id": self.user_id,
            "cycle_number": 1,
            "cycle_length": 28.0,
            "ovulation_day": 30.0,
        }
        res_ov = self.client.post("/api/v1/cycles", json=payload_ov, headers=self.auth_headers)
        self.assertEqual(res_ov.status_code, 422)

    def test_06b_single_cycle_retrieval(self):
        payload = {
            "user_id": self.user_id,
            "cycle_number": 1,
            "cycle_length": 29.5,
            "ovulation_day": 14.5,
            "menses_length": 5.0,
        }
        create_res = self.client.post("/api/v1/cycles", json=payload, headers=self.auth_headers)
        self.assertEqual(create_res.status_code, 201)
        cycle_id = create_res.json()["id"]

        get_res = self.client.get(f"/api/v1/cycles/single/{cycle_id}", headers=self.auth_headers)
        self.assertEqual(get_res.status_code, 200)
        data = get_res.json()
        self.assertEqual(data["id"], cycle_id)
        self.assertEqual(data["cycle_length"], 29.5)
        self.assertEqual(data["ovulation_day"], 14.5)

    def test_06c_update_cycle_success_and_validation(self):
        # Create cycle
        payload = {
            "user_id": self.user_id,
            "cycle_number": 1,
            "cycle_length": 28.0,
            "ovulation_day": 14.0,
        }
        create_res = self.client.post("/api/v1/cycles", json=payload, headers=self.auth_headers)
        self.assertEqual(create_res.status_code, 201)
        cycle_id = create_res.json()["id"]

        # Valid update
        update_payload = {
            "cycle_length": 30.0,
            "ovulation_day": 15.0,
            "menses_length": 6.0,
        }
        put_res = self.client.put(f"/api/v1/cycles/{cycle_id}", json=update_payload, headers=self.auth_headers)
        self.assertEqual(put_res.status_code, 200)
        updated = put_res.json()
        self.assertEqual(updated["cycle_length"], 30.0)
        self.assertEqual(updated["ovulation_day"], 15.0)
        self.assertEqual(updated["menses_length"], 6.0)

        # Invalid update: ovulation >= cycle_length
        invalid_payload = {"ovulation_day": 32.0}
        bad_res = self.client.put(f"/api/v1/cycles/{cycle_id}", json=invalid_payload, headers=self.auth_headers)
        self.assertEqual(bad_res.status_code, 422)

    def test_06d_delete_cycle_and_not_found(self):
        payload = {
            "user_id": self.user_id,
            "cycle_number": 1,
            "cycle_length": 27.0,
        }
        create_res = self.client.post("/api/v1/cycles", json=payload, headers=self.auth_headers)
        cycle_id = create_res.json()["id"]

        # Delete cycle
        del_res = self.client.delete(f"/api/v1/cycles/{cycle_id}", headers=self.auth_headers)
        self.assertEqual(del_res.status_code, 204)

        # Confirm retrieval returns 404
        get_res = self.client.get(f"/api/v1/cycles/single/{cycle_id}", headers=self.auth_headers)
        self.assertEqual(get_res.status_code, 404)

    def test_06e_cross_user_cycle_crud_isolation(self):
        # Create cycle for user A
        payload = {
            "user_id": self.user_id,
            "cycle_number": 1,
            "cycle_length": 28.0,
        }
        create_res = self.client.post("/api/v1/cycles", json=payload, headers=self.auth_headers)
        cycle_id = create_res.json()["id"]

        # Create user B and token
        user_b = User(
            email=f"user_b_{uuid.uuid4().hex[:6]}@example.com",
            password_hash="fakehash",
        )
        self.session.add(user_b)
        self.session.commit()
        token_b = create_access_token(user_id=user_b.id)
        headers_b = {"Authorization": f"Bearer {token_b}"}

        # User B cannot GET user A's cycle
        self.assertEqual(self.client.get(f"/api/v1/cycles/single/{cycle_id}", headers=headers_b).status_code, 403)
        # User B cannot PUT user A's cycle
        self.assertEqual(self.client.put(f"/api/v1/cycles/{cycle_id}", json={"cycle_length": 31.0}, headers=headers_b).status_code, 403)
        # User B cannot DELETE user A's cycle
        self.assertEqual(self.client.delete(f"/api/v1/cycles/{cycle_id}", headers=headers_b).status_code, 403)

    # ──────────────────────────────────────────────────────────────────────────
    # Prediction Persistence Tests
    # ──────────────────────────────────────────────────────────────────────────
    def test_07_prediction_retrieves_stored_db_history(self):
        # Seed 4 completed cycles in PostgreSQL
        for num, (c_len, edo) in enumerate([(28.0, 14.0), (29.0, 15.0), (30.0, 16.0), (28.0, 14.0)], start=1):
            c = Cycle(user_id=self.test_user.id, cycle_number=num, cycle_length=c_len, ovulation_day=edo)
            self.session.add(c)
        self.session.commit()

        # Call prediction with user_id
        pred_payload = {"user_id": self.user_id, "confidence_level": 0.90}
        res = self.client.post("/api/v1/predictions", json=pred_payload, headers=self.auth_headers)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["metadata"]["history_count"], 4)
        self.assertEqual(data["metadata"]["maturity_level"], "t>=4")

    def test_08_valid_prediction_generated_and_persisted(self):
        # Cold-start user prediction (0 cycles)
        res = self.client.post("/api/v1/predictions", json={"user_id": self.user_id, "confidence_level": 0.90}, headers=self.auth_headers)
        self.assertEqual(res.status_code, 200)
        data = res.json()

        # Verify response structure and ID presence
        pred_id = data["id"]
        self.assertIsNotNone(pred_id)
        self.assertEqual(data["user_id"], self.user_id)
        self.assertAlmostEqual(data["cycle_length"]["point"], 29.2456, places=3)

        # Verify record exists in PostgreSQL table
        db_pred = self.session.get(Prediction, uuid.UUID(pred_id))
        self.assertIsNotNone(db_pred)
        self.assertEqual(db_pred.user_id, self.test_user.id)
        self.assertAlmostEqual(db_pred.cycle_point, 29.2456, places=3)
        self.assertTrue(db_pred.is_cold_start)

    def test_09_persisted_prediction_contains_provenance(self):
        res = self.client.post("/api/v1/predictions", json={"user_id": self.user_id, "confidence_level": 0.90}, headers=self.auth_headers)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        pred_id = data["id"]

        db_pred = self.session.get(Prediction, uuid.UUID(pred_id))
        self.assertIn("luna-cycle-04BA", db_pred.model_version)
        self.assertIn("luna-cycle-conformal-05B", db_pred.calibration_version)
        self.assertIn("Statistical prediction interval", db_pred.disclaimer)

    def test_10_get_prediction_history_returns_persisted_records(self):
        # Generate 2 predictions
        self.client.post("/api/v1/predictions", json={"user_id": self.user_id, "confidence_level": 0.90}, headers=self.auth_headers)
        self.client.post("/api/v1/predictions", json={"user_id": self.user_id, "confidence_level": 0.80}, headers=self.auth_headers)

        res = self.client.get(f"/api/v1/predictions/{self.user_id}", headers=self.auth_headers)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(len(data), 2)
        # Verify newest first (created_at desc)
        self.assertEqual(data[0]["cycle_length"]["confidence_level"], 0.80)
        self.assertEqual(data[1]["cycle_length"]["confidence_level"], 0.90)

    def test_11_single_prediction_retrieval(self):
        post_res = self.client.post("/api/v1/predictions", json={"user_id": self.user_id, "confidence_level": 0.90}, headers=self.auth_headers)
        pred_id = post_res.json()["id"]

        get_res = self.client.get(f"/api/v1/predictions/{self.user_id}/{pred_id}", headers=self.auth_headers)
        self.assertEqual(get_res.status_code, 200)
        data = get_res.json()
        self.assertEqual(data["id"], pred_id)
        self.assertEqual(data["user_id"], self.user_id)

    def test_12_unknown_prediction_returns_404(self):
        unknown_pred_id = str(uuid.uuid4())
        res = self.client.get(f"/api/v1/predictions/{self.user_id}/{unknown_pred_id}", headers=self.auth_headers)
        self.assertEqual(res.status_code, 404)

    def test_13_cross_user_prediction_access_returns_404_or_403(self):
        # Create second user
        user2 = User(email="user2@example.com")
        self.session.add(user2)
        self.session.commit()
        user2_id = str(user2.id)
        user2_headers = {"Authorization": f"Bearer {create_access_token(user2.id)}"}

        # Generate prediction for user 1
        post_res = self.client.post("/api/v1/predictions", json={"user_id": self.user_id, "confidence_level": 0.90}, headers=self.auth_headers)
        user1_pred_id = post_res.json()["id"]

        # Attempt to access user 1's prediction using user 2's token under user 2's path -> 404 (not in user 2's records)
        cross_res = self.client.get(f"/api/v1/predictions/{user2_id}/{user1_pred_id}", headers=user2_headers)
        self.assertEqual(cross_res.status_code, 404)
        self.assertIn("not found", cross_res.json()["detail"].lower())

        # Attempt to access user 1's prediction using user 2's token under user 1's path -> 403 (cross-user forbidden)
        cross_path_res = self.client.get(f"/api/v1/predictions/{self.user_id}/{user1_pred_id}", headers=user2_headers)
        self.assertEqual(cross_path_res.status_code, 403)

    def test_14_saved_prediction_not_regenerated(self):
        # Generate prediction when user has 0 cycles
        post_res = self.client.post("/api/v1/predictions", json={"user_id": self.user_id, "confidence_level": 0.90}, headers=self.auth_headers)
        pred_id = post_res.json()["id"]
        saved_point = post_res.json()["cycle_length"]["point"]

        # Now add 5 cycles to user's history
        for num in range(1, 6):
            c = Cycle(user_id=self.test_user.id, cycle_number=num, cycle_length=35.0)
            self.session.add(c)
        self.session.commit()

        # Retrieve saved prediction: MUST remain the cold-start value (29.2456d), NOT recalculated with 35d cycles
        get_res = self.client.get(f"/api/v1/predictions/{self.user_id}/{pred_id}", headers=self.auth_headers)
        self.assertEqual(get_res.status_code, 200)
        self.assertEqual(get_res.json()["cycle_length"]["point"], saved_point)

    # ──────────────────────────────────────────────────────────────────────────
    # Transaction Safety Tests
    # ──────────────────────────────────────────────────────────────────────────
    def test_15_failed_inference_creates_zero_prediction_rows(self):
        # Add cycle to DB with luteal separation < 1.0d (28.0 - 27.5 = 0.5d)
        # This satisfies DB check constraints (27.5 < 28.0), but triggers ML inference ValidationError
        bad_cycle = Cycle(user_id=self.test_user.id, cycle_number=1, cycle_length=28.0, ovulation_day=27.5)
        self.session.add(bad_cycle)
        self.session.commit()

        pred_count_before = self.session.query(Prediction).count()

        # Inference should fail with 422
        res = self.client.post("/api/v1/predictions", json={"user_id": self.user_id, "confidence_level": 0.90}, headers=self.auth_headers)
        self.assertEqual(res.status_code, 422)

        # Zero Prediction rows created
        pred_count_after = self.session.query(Prediction).count()
        self.assertEqual(pred_count_before, pred_count_after)

    def test_16_failed_persistence_rolls_back_transaction(self):
        # Simulate database commit error during persistence
        with patch.object(Session, "commit", side_effect=Exception("Database commit failure")):
            res = self.client.post("/api/v1/predictions", json={"user_id": self.user_id, "confidence_level": 0.90}, headers=self.auth_headers)
            self.assertEqual(res.status_code, 500)

        # Confirm zero Prediction rows in table
        count = self.session.query(Prediction).count()
        self.assertEqual(count, 0)

    # ──────────────────────────────────────────────────────────────────────────
    # Regression Tests
    # ──────────────────────────────────────────────────────────────────────────
    def test_17_health_check_still_works(self):
        res = self.client.get("/health")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json(), {"status": "ok"})

    def test_18_stateless_prediction_still_works(self):
        # Phase 1 stateless call without user_id
        stateless_payload = {
            "cycles": [
                {"cycle_number": 1, "cycle_length": 28.0, "ovulation_day": 14.0},
                {"cycle_number": 2, "cycle_length": 29.0, "ovulation_day": 15.0},
            ],
            "confidence_level": 0.90,
        }
        res = self.client.post("/api/v1/predictions", json=stateless_payload)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIsNone(data["id"])
        self.assertIsNone(data["user_id"])
        self.assertEqual(data["metadata"]["history_count"], 2)

    # ──────────────────────────────────────────────────────────────────────────
    # Phase 3 Audit & Governance Tests
    # ──────────────────────────────────────────────────────────────────────────
    def test_19_confidence_level_stored_without_guarantee_claim(self):
        """Verify 0.90 is stored as confidence level, not an individual or clinical coverage guarantee."""
        res = self.client.post("/api/v1/predictions", json={"user_id": self.user_id, "confidence_level": 0.90}, headers=self.auth_headers)
        self.assertEqual(res.status_code, 200)
        data = res.json()

        # Database values are confidence levels associated with calibration
        db_pred = self.session.get(Prediction, uuid.UUID(data["id"]))
        self.assertEqual(db_pred.cycle_confidence_level, 0.90)
        self.assertEqual(db_pred.ovulation_confidence_level, 0.90)
        self.assertEqual(db_pred.joint_confidence_level, 0.90)

        # Disclaimer explicitly disclaims diagnostic, contraceptive, or individual guarantees
        self.assertIn("Statistical prediction interval", db_pred.disclaimer)
        self.assertIn("Not intended for diagnostic use", db_pred.disclaimer)
        self.assertNotIn("guaranteed 90%", db_pred.disclaimer.lower())

    def test_20_model_version_classified_as_application_and_research_provenance(self):
        """Verify v1.0.0 represents application release, while research provenance preserves frozen identifiers."""
        res = self.client.post("/api/v1/predictions", json={"user_id": self.user_id, "confidence_level": 0.90}, headers=self.auth_headers)
        self.assertEqual(res.status_code, 200)
        data = res.json()

        db_pred = self.session.get(Prediction, uuid.UUID(data["id"]))
        meta = db_pred.metadata_json
        self.assertIsNotNone(meta)

        # Application release version
        self.assertEqual(meta["application_version"], "v1.0.0")
        self.assertEqual(meta["provenance"]["application_engine_version"], "v1.0.0")

        # Frozen research artifact identifiers are fully preserved, not replaced by v1.0.0
        self.assertEqual(meta["provenance"]["cycle_point_model"], "luna-cycle-04BA")
        self.assertEqual(meta["provenance"]["edo_point_model"], "luna-edo-histmean-06")
        self.assertEqual(meta["provenance"]["cycle_calibration"], "luna-cycle-conformal-05B")
        self.assertEqual(meta["provenance"]["edo_calibration"], "luna-edo-conformal-07B")
        self.assertEqual(meta["provenance"]["joint_calibration"], "luna-joint-conformal-09B")
        self.assertEqual(meta["provenance"]["coherence_constraint"], "luna-coherence-constrained-09C")

        # Database columns retain compound research identifiers
        self.assertEqual(db_pred.model_version, "luna-cycle-04BA+luna-edo-histmean-06")
        self.assertEqual(
            db_pred.calibration_version,
            "luna-cycle-conformal-05B+luna-edo-conformal-07B+luna-coherence-constrained-09C",
        )

    def test_21_prediction_input_linkage_matches_cycles_used(self):
        """Verify input cycle IDs in metadata match completed cycles used, in order, and handle deletion safely."""
        cycle_ids = []
        for num, (c_len, edo) in enumerate([(27.0, 13.0), (28.0, 14.0), (29.0, 15.0)], start=1):
            c = Cycle(user_id=self.test_user.id, cycle_number=num, cycle_length=c_len, ovulation_day=edo)
            self.session.add(c)
            self.session.flush()
            cycle_ids.append(str(c.id))
        self.session.commit()

        res = self.client.post("/api/v1/predictions", json={"user_id": self.user_id, "confidence_level": 0.90}, headers=self.auth_headers)
        self.assertEqual(res.status_code, 200)
        data = res.json()

        db_pred = self.session.get(Prediction, uuid.UUID(data["id"]))
        self.assertEqual(db_pred.input_cycle_ids, cycle_ids)
        self.assertEqual(db_pred.metadata_json["input_cycles_count"], 3)

        # Deleting one input cycle does NOT corrupt the persisted prediction record or its snapshot
        first_cycle = self.session.get(Cycle, uuid.UUID(cycle_ids[0]))
        self.session.delete(first_cycle)
        self.session.commit()

        self.session.expire_all()
        db_pred_reloaded = self.session.get(Prediction, uuid.UUID(data["id"]))
        self.assertIsNotNone(db_pred_reloaded)
        self.assertEqual(db_pred_reloaded.input_cycle_ids, cycle_ids)
        self.assertEqual(db_pred_reloaded.metadata_json["input_cycles_count"], 3)

    def test_22_prediction_uses_all_completed_cycles_at_request_time(self):
        """Verify prediction consumes all completed cycles present in DB at request time."""
        c1 = Cycle(user_id=self.test_user.id, cycle_number=1, cycle_length=28.0, ovulation_day=14.0)
        self.session.add(c1)
        self.session.commit()

        res1 = self.client.post("/api/v1/predictions", json={"user_id": self.user_id, "confidence_level": 0.90}, headers=self.auth_headers)
        self.assertEqual(res1.status_code, 200)
        self.assertEqual(res1.json()["metadata"]["history_count"], 1)

        # Add second cycle later
        c2 = Cycle(user_id=self.test_user.id, cycle_number=2, cycle_length=30.0, ovulation_day=16.0)
        self.session.add(c2)
        self.session.commit()

        res2 = self.client.post("/api/v1/predictions", json={"user_id": self.user_id, "confidence_level": 0.90}, headers=self.auth_headers)
        self.assertEqual(res2.status_code, 200)
        self.assertEqual(res2.json()["metadata"]["history_count"], 2)

        # Earlier prediction remains immutable
        db_pred1 = self.session.get(Prediction, uuid.UUID(res1.json()["id"]))
        self.assertEqual(db_pred1.history_count, 1)

    def test_23_no_historical_as_of_guarantee_claimed_or_supported(self):
        """Verify endpoint uses all available completed cycles, with no explicit as-of historical cutoff."""
        for num in range(1, 4):
            c = Cycle(user_id=self.test_user.id, cycle_number=num, cycle_length=28.0, ovulation_day=14.0)
            self.session.add(c)
        self.session.commit()

        # Normal request uses all 3 cycles
        res = self.client.post("/api/v1/predictions", json={"user_id": self.user_id, "confidence_level": 0.90}, headers=self.auth_headers)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["metadata"]["history_count"], 3)


if __name__ == "__main__":
    unittest.main()
