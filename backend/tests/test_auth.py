"""
LUNA Backend Phase 4 Authentication & Authorization Integration Tests
====================================================================
Verifies account registration, credential authentication, JWT token issuance,
token validation, and strict cross-user ownership isolation on protected endpoints.
Executed against the isolated PostgreSQL test database (luna_test).
"""

import uuid
from datetime import timedelta
import unittest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.main import app
from backend.app.config import settings
from backend.app.db.database import get_db, get_engine, get_session_factory
from backend.app.db.models import User, Cycle, Prediction, PredictionFeedback
from backend.app.core.limiter import limiter
from backend.app.core.security import create_access_token, verify_password
from backend.tests.db_guard import validate_test_database_url, truncate_test_tables


class TestLunaAuthenticationPhase4(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        validate_test_database_url(settings.TEST_DATABASE_URL)
        cls.SessionFactory = get_session_factory(settings.TEST_DATABASE_URL)
        cls.engine = cls.SessionFactory.kw["bind"]
        cls._prev_limiter_enabled = limiter.enabled
        limiter.enabled = False
        limiter.reset()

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
        limiter.enabled = cls._prev_limiter_enabled
        limiter.reset()
        app.dependency_overrides.clear()
        if hasattr(cls, "engine") and cls.engine:
            cls.engine.dispose()
        if hasattr(cls, "SessionFactory") and hasattr(cls.SessionFactory, "kw"):
            sf_bind = cls.SessionFactory.kw.get("bind")
            if sf_bind and sf_bind is not cls.engine:
                sf_bind.dispose()

    def setUp(self):
        self.session: Session = self.SessionFactory()
        # Clean test tables strictly on luna_test
        truncate_test_tables(self.session)

    def tearDown(self):
        self.session.rollback()
        self.session.close()

    # ──────────────────────────────────────────────────────────────────────────
    # Registration Tests
    # ──────────────────────────────────────────────────────────────────────────
    def test_01_successful_registration(self):
        payload = {"email": "test@example.com", "password": "SecurePassword123"}
        res = self.client.post("/api/v1/auth/register", json=payload)
        self.assertEqual(res.status_code, 201)
        data = res.json()
        self.assertIn("id", data)
        self.assertEqual(data["email"], "test@example.com")
        self.assertNotIn("password", data)
        self.assertNotIn("password_hash", data)

        # Verify password is saved hashed in DB
        db_user = self.session.get(User, uuid.UUID(data["id"]))
        self.assertIsNotNone(db_user)
        self.assertNotEqual(db_user.password_hash, "SecurePassword123")
        self.assertTrue(verify_password("SecurePassword123", db_user.password_hash))

    def test_02_duplicate_email_rejected_with_409(self):
        payload = {"email": "dupe@example.com", "password": "SecurePassword123"}
        res1 = self.client.post("/api/v1/auth/register", json=payload)
        self.assertEqual(res1.status_code, 201)

        res2 = self.client.post("/api/v1/auth/register", json=payload)
        self.assertEqual(res2.status_code, 409)
        self.assertIn("already exists", res2.json()["detail"].lower())

    def test_03_short_password_rejected(self):
        payload = {"email": "short@example.com", "password": "short"}
        res = self.client.post("/api/v1/auth/register", json=payload)
        self.assertEqual(res.status_code, 422)

    # ──────────────────────────────────────────────────────────────────────────
    # Login Tests
    # ──────────────────────────────────────────────────────────────────────────
    def test_04_valid_login_returns_token(self):
        # Register user first
        self.client.post("/api/v1/auth/register", json={"email": "login@example.com", "password": "MyPassword123"})

        login_res = self.client.post("/api/v1/auth/login", json={"email": "login@example.com", "password": "MyPassword123"})
        self.assertEqual(login_res.status_code, 200)
        data = login_res.json()
        self.assertIn("access_token", data)
        self.assertEqual(data["token_type"], "bearer")

    def test_05_invalid_password_rejected_with_401(self):
        self.client.post("/api/v1/auth/register", json={"email": "login2@example.com", "password": "CorrectPassword123"})

        res = self.client.post("/api/v1/auth/login", json={"email": "login2@example.com", "password": "WrongPassword"})
        self.assertEqual(res.status_code, 401)
        self.assertEqual(res.headers.get("WWW-Authenticate"), "Bearer")

    def test_06_nonexistent_user_rejected_with_generic_401(self):
        res = self.client.post("/api/v1/auth/login", json={"email": "nonexistent@example.com", "password": "AnyPassword123"})
        self.assertEqual(res.status_code, 401)
        # Verify generic error message avoids user enumeration
        self.assertEqual(res.json()["detail"], "Incorrect email or password.")

    # ──────────────────────────────────────────────────────────────────────────
    # Token & Dependency Tests
    # ──────────────────────────────────────────────────────────────────────────
    def test_07_get_me_with_valid_token(self):
        reg = self.client.post("/api/v1/auth/register", json={"email": "me@example.com", "password": "MyPassword123"}).json()
        token = self.client.post("/api/v1/auth/login", json={"email": "me@example.com", "password": "MyPassword123"}).json()["access_token"]

        res = self.client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["id"], reg["id"])
        self.assertEqual(data["email"], "me@example.com")

    def test_08_missing_token_returns_401(self):
        res = self.client.get("/api/v1/auth/me")
        self.assertEqual(res.status_code, 401)

    def test_09_malformed_token_returns_401(self):
        res = self.client.get("/api/v1/auth/me", headers={"Authorization": "Bearer not-a-valid-token"})
        self.assertEqual(res.status_code, 401)

    def test_10_expired_token_returns_401(self):
        reg = self.client.post("/api/v1/auth/register", json={"email": "exp@example.com", "password": "MyPassword123"}).json()
        expired_token = create_access_token(
            user_id=uuid.UUID(reg["id"]),
            expires_delta=timedelta(seconds=-10),  # expired in past
        )
        res = self.client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired_token}"})
        self.assertEqual(res.status_code, 401)
        self.assertIn("expired", res.json()["detail"].lower())

    def test_11_token_with_deleted_user_returns_401(self):
        reg = self.client.post("/api/v1/auth/register", json={"email": "del@example.com", "password": "MyPassword123"}).json()
        user_uuid = uuid.UUID(reg["id"])
        token = create_access_token(user_id=user_uuid)

        # Delete user from DB
        db_user = self.session.get(User, user_uuid)
        self.session.delete(db_user)
        self.session.commit()

        res = self.client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
        self.assertEqual(res.status_code, 401)

    # ──────────────────────────────────────────────────────────────────────────
    # Cross-User Authorization Boundary Tests (User A vs User B)
    # ──────────────────────────────────────────────────────────────────────────
    def test_12_cross_user_isolation_boundaries(self):
        # Create User A
        reg_a = self.client.post("/api/v1/auth/register", json={"email": "user_a@example.com", "password": "PasswordUserA123"}).json()
        token_a = self.client.post("/api/v1/auth/login", json={"email": "user_a@example.com", "password": "PasswordUserA123"}).json()["access_token"]
        headers_a = {"Authorization": f"Bearer {token_a}"}
        id_a = reg_a["id"]

        # Create User B
        reg_b = self.client.post("/api/v1/auth/register", json={"email": "user_b@example.com", "password": "PasswordUserB123"}).json()
        token_b = self.client.post("/api/v1/auth/login", json={"email": "user_b@example.com", "password": "PasswordUserB123"}).json()["access_token"]
        headers_b = {"Authorization": f"Bearer {token_b}"}
        id_b = reg_b["id"]

        # User B logs a completed cycle
        cycle_b_payload = {
            "user_id": id_b,
            "cycle_number": 1,
            "cycle_length": 28.0,
            "ovulation_day": 14.0,
        }
        res_cycle_b = self.client.post("/api/v1/cycles", json=cycle_b_payload, headers=headers_b)
        self.assertEqual(res_cycle_b.status_code, 201)

        # User B generates a prediction
        pred_b_res = self.client.post("/api/v1/predictions", json={"user_id": id_b, "confidence_level": 0.90}, headers=headers_b)
        self.assertEqual(pred_b_res.status_code, 200)
        pred_b_id = pred_b_res.json()["id"]

        # ── 1. User A cannot create cycle for User B (403) ──
        bad_cycle = {
            "user_id": id_b,
            "cycle_number": 2,
            "cycle_length": 29.0,
            "ovulation_day": 14.0,
        }
        res_attack_cycle = self.client.post("/api/v1/cycles", json=bad_cycle, headers=headers_a)
        self.assertEqual(res_attack_cycle.status_code, 403)

        # ── 2. User A cannot list User B's cycles (403) ──
        res_attack_list_cycles = self.client.get(f"/api/v1/cycles/{id_b}", headers=headers_a)
        self.assertEqual(res_attack_list_cycles.status_code, 403)

        # ── 3. User A cannot generate prediction for User B (403) ──
        bad_pred = {"user_id": id_b, "confidence_level": 0.90}
        res_attack_pred = self.client.post("/api/v1/predictions", json=bad_pred, headers=headers_a)
        self.assertEqual(res_attack_pred.status_code, 403)

        # ── 4. User A cannot list User B's predictions (403) ──
        res_attack_list_preds = self.client.get(f"/api/v1/predictions/{id_b}", headers=headers_a)
        self.assertEqual(res_attack_list_preds.status_code, 403)

        # ── 5. User A cannot retrieve User B's prediction by ID (403) ──
        res_attack_get_pred = self.client.get(f"/api/v1/predictions/{id_b}/{pred_b_id}", headers=headers_a)
        self.assertEqual(res_attack_get_pred.status_code, 403)

        # ── 6. User A CAN perform all operations for User A ──
        own_cycle = {
            "user_id": id_a,
            "cycle_number": 1,
            "cycle_length": 30.0,
            "ovulation_day": 15.0,
        }
        res_own_cycle = self.client.post("/api/v1/cycles", json=own_cycle, headers=headers_a)
        self.assertEqual(res_own_cycle.status_code, 201)

        res_own_cycles = self.client.get(f"/api/v1/cycles/{id_a}", headers=headers_a)
        self.assertEqual(res_own_cycles.status_code, 200)
        self.assertEqual(len(res_own_cycles.json()), 1)

        res_own_pred = self.client.post("/api/v1/predictions", json={"user_id": id_a, "confidence_level": 0.90}, headers=headers_a)
        self.assertEqual(res_own_pred.status_code, 200)
        own_pred_id = res_own_pred.json()["id"]

        res_own_preds = self.client.get(f"/api/v1/predictions/{id_a}", headers=headers_a)
        self.assertEqual(res_own_preds.status_code, 200)
        self.assertEqual(len(res_own_preds.json()), 1)

        res_own_single = self.client.get(f"/api/v1/predictions/{id_a}/{own_pred_id}", headers=headers_a)
        self.assertEqual(res_own_single.status_code, 200)
        self.assertEqual(res_own_single.json()["id"], own_pred_id)

    def test_13_health_endpoint_remains_public(self):
        res = self.client.get("/health")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json(), {"status": "ok"})

    def test_14_refresh_token_flow_and_rotation(self):
        """Login issues HttpOnly refresh cookie; /refresh rotates token and sets new cookie."""
        # 1. Register and login
        reg_payload = {"email": "refresh_user@example.com", "password": "Password123!"}
        self.client.post("/api/v1/auth/register", json=reg_payload)

        login_res = self.client.post("/api/v1/auth/login", json=reg_payload)
        self.assertEqual(login_res.status_code, 200)
        self.assertIn("access_token", login_res.json())
        self.assertIn("luna_refresh_token", login_res.cookies)

        old_refresh_cookie = login_res.cookies.get("luna_refresh_token")
        self.assertTrue(bool(old_refresh_cookie))

        # 2. Call /refresh with the cookie
        refresh_res = self.client.post("/api/v1/auth/refresh")
        self.assertEqual(refresh_res.status_code, 200)
        new_token = refresh_res.json().get("access_token")
        self.assertTrue(bool(new_token))
        new_refresh_cookie = refresh_res.cookies.get("luna_refresh_token")
        self.assertTrue(bool(new_refresh_cookie))
        # Verify rotation changed the cookie
        self.assertNotEqual(old_refresh_cookie, new_refresh_cookie)

    def test_15_logout_revokes_refresh_token(self):
        """Logout clears the refresh cookie and revokes the token in PostgreSQL."""
        reg_payload = {"email": "logout_user@example.com", "password": "Password123!"}
        self.client.post("/api/v1/auth/register", json=reg_payload)

        login_res = self.client.post("/api/v1/auth/login", json=reg_payload)
        self.assertEqual(login_res.status_code, 200)

        # Logout
        logout_res = self.client.post("/api/v1/auth/logout")
        self.assertEqual(logout_res.status_code, 200)

        # Attempting refresh after logout fails with 401
        post_logout_refresh = self.client.post("/api/v1/auth/refresh")
        self.assertEqual(post_logout_refresh.status_code, 401)

    def test_16_data_export(self):
        """GET /api/v1/auth/export returns complete structured data export."""
        reg_payload = {"email": "export_user@example.com", "password": "Password123!"}
        reg_res = self.client.post("/api/v1/auth/register", json=reg_payload)
        user_id = reg_res.json()["id"]

        login_res = self.client.post("/api/v1/auth/login", json=reg_payload)
        token = login_res.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        export_res = self.client.get("/api/v1/auth/export", headers=headers)
        self.assertEqual(export_res.status_code, 200)
        export_data = export_res.json()
        self.assertIn("user_id", export_data)
        self.assertEqual(export_data["email"], "export_user@example.com")
        self.assertIn("cycles", export_data)
        self.assertIn("predictions", export_data)
        self.assertIn("export_timestamp", export_data)

    def test_17_account_deletion_cascades(self):
        """DELETE /api/v1/auth/me deletes user and cascades to cycles, predictions, and tokens."""
        reg_payload = {"email": "delete_user@example.com", "password": "Password123!"}
        reg_res = self.client.post("/api/v1/auth/register", json=reg_payload)
        user_id = uuid.UUID(reg_res.json()["id"])

        login_res = self.client.post("/api/v1/auth/login", json=reg_payload)
        token = login_res.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Add a cycle
        self.client.post(
            "/api/v1/cycles",
            json={"user_id": str(user_id), "cycle_number": 1, "cycle_length": 29.0},
            headers=headers,
        )

        # Delete account
        del_res = self.client.delete("/api/v1/auth/me", headers=headers)
        self.assertEqual(del_res.status_code, 200)

        # Confirm user is removed from database
        self.assertIsNone(self.session.get(User, user_id))


if __name__ == "__main__":
    unittest.main()
