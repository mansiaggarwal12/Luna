"""
LUNA Security Regression Test Suite
===================================
Verifies security invariants across the backend application:
- Password hashes are never returned in responses
- Invalid / expired JWT tokens are rejected (401 Unauthorized)
- Cross-user resource access is rejected (403 Forbidden)
- No configuration or secret-leaking endpoints exist (404 Not Found)
- All test fixtures and sessions are strictly isolated to luna_test
"""

import uuid
import datetime
from datetime import timezone, timedelta
import jwt
import unittest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.main import app
from backend.app.config import settings
from backend.app.db.database import get_db, get_engine, get_session_factory
from backend.app.db.models.user import User
from backend.app.db.models.prediction import Prediction
from backend.app.services.auth_service import create_access_token
from backend.tests.db_guard import validate_test_database_url, truncate_test_tables


class SecurityRegressionTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        validate_test_database_url(settings.TEST_DATABASE_URL)
        cls.SessionFactory = get_session_factory(settings.TEST_DATABASE_URL)
        cls.engine = cls.SessionFactory.kw["bind"]

    @classmethod
    def tearDownClass(cls):
        try:
            app.dependency_overrides.clear()
        finally:
            if hasattr(cls, "engine") and cls.engine:
                cls.engine.dispose()
            if hasattr(cls, "SessionFactory") and hasattr(cls.SessionFactory, "kw"):
                sf_bind = cls.SessionFactory.kw.get("bind")
                if sf_bind and sf_bind is not cls.engine:
                    sf_bind.dispose()

    def setUp(self):
        # Override FastAPI get_db dependency to point strictly to luna_test
        def _get_test_db():
            session = self.SessionFactory()
            try:
                yield session
            finally:
                session.close()

        app.dependency_overrides[get_db] = _get_test_db
        self.client = TestClient(app, raise_server_exceptions=False)
        self.session: Session = self.SessionFactory()

        # Safely clean test tables in luna_test before each test
        truncate_test_tables(self.session)

        # Create two distinct test users in luna_test
        self.user_a = User(
            id=uuid.uuid4(),
            email=f"sec_user_a_{uuid.uuid4().hex[:8]}@example.com",
            password_hash="fakehash_a",
        )
        self.user_b = User(
            id=uuid.uuid4(),
            email=f"sec_user_b_{uuid.uuid4().hex[:8]}@example.com",
            password_hash="fakehash_b",
        )
        self.session.add_all([self.user_a, self.user_b])
        self.session.commit()

        self.token_a = create_access_token(self.user_a.id)
        self.token_b = create_access_token(self.user_b.id)
        self.headers_a = {"Authorization": f"Bearer {self.token_a}"}
        self.headers_b = {"Authorization": f"Bearer {self.token_b}"}

    def tearDown(self):
        try:
            if hasattr(self, "session") and self.session:
                self.session.rollback()
                self.session.close()
        finally:
            app.dependency_overrides.pop(get_db, None)

    def test_01_password_hash_not_in_registration_response(self):
        """Registering a new account must never return password_hash."""
        unique_email = f"new_sec_{uuid.uuid4().hex[:8]}@example.com"
        res = self.client.post(
            "/api/v1/auth/register",
            json={"email": unique_email, "password": "SecurePassword123!"},
        )
        self.assertEqual(res.status_code, 201)
        data = res.json()
        self.assertNotIn("password", data)
        self.assertNotIn("password_hash", data)

    def test_02_password_hash_not_in_auth_me_response(self):
        """GET /api/v1/auth/me must return user identity without password_hash."""
        res = self.client.get("/api/v1/auth/me", headers=self.headers_a)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["id"], str(self.user_a.id))
        self.assertEqual(data["email"], self.user_a.email)
        self.assertNotIn("password", data)
        self.assertNotIn("password_hash", data)

    def test_03_invalid_jwt_rejected(self):
        """Requests with malformed or tampered JWT tokens return 401 Unauthorized."""
        res = self.client.get(
            "/api/v1/auth/me",
            headers={"Authorization": "Bearer invalid.jwt.token"},
        )
        self.assertEqual(res.status_code, 401)
        self.assertIn("Invalid authentication token", res.json()["detail"])

    def test_04_expired_jwt_rejected(self):
        """Requests with expired JWT tokens return 401 Unauthorized."""
        expired_payload = {
            "sub": str(self.user_a.id),
            "exp": datetime.datetime.now(timezone.utc) - timedelta(minutes=10),
            "iat": datetime.datetime.now(timezone.utc) - timedelta(minutes=40),
        }
        expired_token = jwt.encode(
            expired_payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM
        )
        res = self.client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {expired_token}"},
        )
        self.assertEqual(res.status_code, 401)
        self.assertIn("Authentication token has expired", res.json()["detail"])

    def test_05_cross_user_cycle_access_forbidden(self):
        """User B cannot view User A's cycles (403 Forbidden)."""
        res = self.client.get(f"/api/v1/cycles/{self.user_a.id}", headers=self.headers_b)
        self.assertEqual(res.status_code, 403)

    def test_06_cross_user_prediction_access_forbidden(self):
        """User B cannot view User A's predictions (403 Forbidden)."""
        res = self.client.get(f"/api/v1/predictions/{self.user_a.id}", headers=self.headers_b)
        self.assertEqual(res.status_code, 403)

    def test_07_cross_user_evaluation_access_forbidden(self):
        """User B cannot view User A's evaluation dashboard (403 Forbidden)."""
        res = self.client.get(f"/api/v1/evaluation/{self.user_a.id}", headers=self.headers_b)
        self.assertEqual(res.status_code, 403)

    def test_08_no_secret_dump_endpoints_exist(self):
        """Verify no administrative config or secret dump endpoints exist."""
        for path in ["/config", "/env", "/api/v1/config", "/api/v1/secrets", "/debug"]:
            res = self.client.get(path)
            self.assertEqual(res.status_code, 404)


if __name__ == "__main__":
    unittest.main()
