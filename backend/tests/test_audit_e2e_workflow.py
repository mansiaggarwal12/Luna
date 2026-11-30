"""
LUNA End-to-End Workflow Integration Test
=========================================
Comprehensive integration test simulating complete user journey:
1. Registration
2. Login & JWT access token / HttpOnly refresh cookie
3. Identity verification (/api/v1/auth/me)
4. Cycle CRUD (create, read list, update, get single)
5. Statistical Prediction Generation (shrinkage, intervals, phase coherence)
6. Prediction Feedback Recording
7. Evaluation Dashboard Metrics
8. Cycle Deletion & Recalculation safety
9. Token Refresh & Rotation
10. Logout & Session Revocation
"""

import uuid
import unittest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.config import settings
from backend.app.db.database import get_db, get_session_factory
from backend.tests.db_guard import validate_test_database_url, truncate_test_tables


class TestLunaE2EWorkflow(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        validate_test_database_url(settings.TEST_DATABASE_URL)
        cls.session_factory = get_session_factory(settings.TEST_DATABASE_URL)

        def _override_get_db():
            db = cls.session_factory()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = _override_get_db
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls):
        app.dependency_overrides.pop(get_db, None)

    def setUp(self):
        session = self.session_factory()
        try:
            truncate_test_tables(session)
        finally:
            session.close()

    def test_complete_user_lifecycle(self):
        # 1. Registration
        user_email = f"e2e_{uuid.uuid4().hex[:6]}@example.com"
        user_pwd = "SecurePassword123!"
        reg_res = self.client.post("/api/v1/auth/register", json={
            "email": user_email,
            "password": user_pwd,
        })
        self.assertEqual(reg_res.status_code, 201)
        user_id = reg_res.json()["id"]

        # 2. Login
        login_res = self.client.post("/api/v1/auth/login", json={
            "email": user_email,
            "password": user_pwd,
        })
        self.assertEqual(login_res.status_code, 200)
        token_data = login_res.json()
        access_token = token_data["access_token"]
        auth_headers = {"Authorization": f"Bearer {access_token}"}
        self.assertIn("luna_refresh_token", login_res.cookies)

        # 3. Auth Me
        me_res = self.client.get("/api/v1/auth/me", headers=auth_headers)
        self.assertEqual(me_res.status_code, 200)
        self.assertEqual(me_res.json()["id"], user_id)

        # 4. Cycle CRUD
        c1_res = self.client.post("/api/v1/cycles", json={
            "user_id": user_id,
            "cycle_number": 1,
            "cycle_length": 28.0,
            "ovulation_day": 14.0,
            "menses_length": 5.0,
            "start_date": "2026-01-01",
        }, headers=auth_headers)
        self.assertEqual(c1_res.status_code, 201)
        c1_id = c1_res.json()["id"]

        c2_res = self.client.post("/api/v1/cycles", json={
            "user_id": user_id,
            "cycle_number": 2,
            "cycle_length": 30.0,
            "ovulation_day": 15.0,
            "menses_length": 4.0,
            "start_date": "2026-01-29",
        }, headers=auth_headers)
        self.assertEqual(c2_res.status_code, 201)
        c2_id = c2_res.json()["id"]

        list_res = self.client.get(f"/api/v1/cycles/{user_id}", headers=auth_headers)
        self.assertEqual(list_res.status_code, 200)
        cycles_list = list_res.json()
        self.assertEqual(len(cycles_list), 2)

        update_res = self.client.put(f"/api/v1/cycles/{c2_id}", json={
            "cycle_length": 29.0,
            "ovulation_day": 14.5,
        }, headers=auth_headers)
        self.assertEqual(update_res.status_code, 200)
        self.assertEqual(update_res.json()["cycle_length"], 29.0)

        single_res = self.client.get(f"/api/v1/cycles/single/{c2_id}", headers=auth_headers)
        self.assertEqual(single_res.status_code, 200)
        self.assertEqual(single_res.json()["cycle_length"], 29.0)

        # 5. Statistical Prediction Generation
        pred_res = self.client.post("/api/v1/predictions", json={
            "user_id": user_id,
            "confidence_level": 0.90,
        }, headers=auth_headers)
        self.assertEqual(pred_res.status_code, 200)
        pred_data = pred_res.json()
        pred_id = pred_data["id"]

        cycle_pred = pred_data["cycle_length"]
        ov_pred = pred_data["ovulation_day"]
        joint_region = pred_data["joint_prediction"]
        metadata = pred_data["metadata"]

        self.assertGreater(cycle_pred["point"], 0)
        self.assertTrue(cycle_pred["lower"] <= cycle_pred["point"] <= cycle_pred["upper"])
        self.assertGreater(ov_pred["point"], 0)
        self.assertTrue(ov_pred["lower"] <= ov_pred["point"] <= ov_pred["upper"])
        self.assertGreaterEqual(joint_region["min_implied_luteal"], 1.0)
        self.assertEqual(metadata["history_count"], 2)

        # 6. Record Prediction Feedback
        fb_res = self.client.post(f"/api/v1/predictions/{pred_id}/feedback", json={
            "actual_cycle_length": 28.5,
            "actual_ovulation_day": 14.0,
        }, headers=auth_headers)
        self.assertEqual(fb_res.status_code, 201)

        # 7. Evaluation Dashboard Metrics
        eval_res = self.client.get(f"/api/v1/evaluation/{user_id}", headers=auth_headers)
        self.assertEqual(eval_res.status_code, 200)
        eval_data = eval_res.json()
        self.assertGreaterEqual(eval_data["summary"]["cycle_evaluated_count"], 1)

        # 8. Cycle Deletion
        del_res = self.client.delete(f"/api/v1/cycles/{c1_id}", headers=auth_headers)
        self.assertEqual(del_res.status_code, 204)
        self.assertEqual(self.client.get(f"/api/v1/cycles/single/{c1_id}", headers=auth_headers).status_code, 404)

        # 9. Token Refresh & Logout
        refresh_res = self.client.post("/api/v1/auth/refresh", cookies=login_res.cookies)
        self.assertEqual(refresh_res.status_code, 200)
        new_token = refresh_res.json()["access_token"]
        new_auth_headers = {"Authorization": f"Bearer {new_token}"}

        logout_res = self.client.post("/api/v1/auth/logout", cookies=refresh_res.cookies, headers=new_auth_headers)
        self.assertEqual(logout_res.status_code, 200)

        # Old refresh cookie revoked
        revoked_res = self.client.post("/api/v1/auth/refresh", cookies=refresh_res.cookies)
        self.assertEqual(revoked_res.status_code, 401)
