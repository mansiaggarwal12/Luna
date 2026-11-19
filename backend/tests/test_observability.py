"""
LUNA Observability & Production Hardening Tests
==============================================
Verifies request correlation (X-Request-ID), structured logging, liveness probe (/health),
readiness probe (/health/ready, /ready), production secret validation, and generic 500 error handling.
Ensures readiness probes are tested against the isolated test database (luna_test), never luna_db.
"""

import os
import unittest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from backend.app.main import app
from backend.app.config import Settings, settings, INSECURE_DEV_SECRET
from backend.app.db.database import get_db, get_engine, get_session_factory
from backend.tests.db_guard import validate_test_database_url


class ObservabilityTestCase(unittest.TestCase):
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
        # Override FastAPI get_db dependency so readiness checks strictly target luna_test
        def _get_test_db():
            session = self.SessionFactory()
            try:
                yield session
            finally:
                session.close()

        app.dependency_overrides[get_db] = _get_test_db
        self.client = TestClient(app)

    def tearDown(self):
        # Always clean up dependency overrides after each test
        app.dependency_overrides.pop(get_db, None)

    def test_01_request_id_generated_when_missing(self):
        """Incoming requests without X-Request-ID receive a generated correlation ID."""
        res = self.client.get("/health")
        self.assertEqual(res.status_code, 200)
        req_id = res.headers.get("X-Request-ID")
        self.assertIsNotNone(req_id)
        self.assertEqual(len(req_id), 32)  # 32-char hex UUID

    def test_02_request_id_propagated_when_provided(self):
        """Incoming X-Request-ID is sanitized, attached to context, and echoed in response."""
        custom_id = "luna-trace-uuid-12345"
        res = self.client.get("/health", headers={"X-Request-ID": custom_id})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.headers.get("X-Request-ID"), custom_id)

    def test_03_liveness_probe(self):
        """GET /health verifies process liveness without performing DB queries or ML inference."""
        res = self.client.get("/health")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json(), {"status": "ok"})

    def test_04_readiness_probe_success(self):
        """GET /health/ready returns 200 OK when test database is connected."""
        res = self.client.get("/health/ready")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["status"], "ready")
        self.assertEqual(data["database"], "connected")

        # Verify /ready alias
        alias_res = self.client.get("/ready")
        self.assertEqual(alias_res.status_code, 200)
        self.assertEqual(alias_res.json(), {"status": "ready", "database": "connected"})

    def test_05_readiness_probe_database_failure(self):
        """GET /health/ready returns 503 when database is unreachable without leaking credentials."""
        with patch("sqlalchemy.orm.Session.execute", side_effect=OperationalError("Connection failed", None, None)):
            res = self.client.get("/health/ready")
            self.assertEqual(res.status_code, 503)
            data = res.json()
            self.assertEqual(data["status"], "not_ready")
            self.assertEqual(data["database"], "disconnected")
            # Must not expose database URLs, passwords, or stack traces
            self.assertNotIn("Connection failed", str(data))
            self.assertNotIn("postgresql", str(data))

    def test_06_generic_500_handler_masks_internals_and_includes_request_id(self):
        """Uncaught exceptions return generic HTTP 500 with request_id and no stack traces."""
        client_no_raise = TestClient(app, raise_server_exceptions=False)
        with patch("backend.app.api.routes.health.HealthResponse", side_effect=RuntimeError("Secret database error")):
            res = client_no_raise.get("/health")
            self.assertEqual(res.status_code, 500)
            data = res.json()
            self.assertEqual(data["detail"], "Internal prediction service error.")
            self.assertIn("request_id", data)
            self.assertIsNotNone(res.headers.get("X-Request-ID"))
            # Strictly verify internal error was not leaked
            self.assertNotIn("Secret database error", str(data))
            self.assertNotIn("RuntimeError", str(data))

    def test_07_production_secret_validation_rejects_insecure_key(self):
        """In production mode, Settings must reject the default insecure secret."""
        old_env = os.environ.get("ENVIRONMENT")
        old_key = os.environ.get("JWT_SECRET_KEY")
        try:
            os.environ["ENVIRONMENT"] = "production"
            os.environ["JWT_SECRET_KEY"] = INSECURE_DEV_SECRET
            with self.assertRaises(ValueError) as ctx:
                Settings()
            self.assertIn("JWT_SECRET_KEY must be explicitly set", str(ctx.exception))
        finally:
            if old_env is not None:
                os.environ["ENVIRONMENT"] = old_env
            else:
                os.environ.pop("ENVIRONMENT", None)
            if old_key is not None:
                os.environ["JWT_SECRET_KEY"] = old_key
            else:
                os.environ.pop("JWT_SECRET_KEY", None)

    def test_08_production_secret_validation_rejects_short_key(self):
        """In production mode, Settings must reject a secret shorter than 32 characters."""
        old_env = os.environ.get("ENVIRONMENT")
        old_key = os.environ.get("JWT_SECRET_KEY")
        try:
            os.environ["ENVIRONMENT"] = "production"
            os.environ["JWT_SECRET_KEY"] = "short-secret-key-123"
            with self.assertRaises(ValueError) as ctx:
                Settings()
            self.assertIn("at least 32 characters long", str(ctx.exception))
        finally:
            if old_env is not None:
                os.environ["ENVIRONMENT"] = old_env
            else:
                os.environ.pop("ENVIRONMENT", None)
            if old_key is not None:
                os.environ["JWT_SECRET_KEY"] = old_key
            else:
                os.environ.pop("JWT_SECRET_KEY", None)

    def test_09_production_validation_rejects_cors_wildcard(self):
        """In production mode, Settings must reject wildcard '*' in CORS origins."""
        old_env = os.environ.get("ENVIRONMENT")
        old_origins = os.environ.get("LUNA_ALLOWED_ORIGINS")
        old_key = os.environ.get("JWT_SECRET_KEY")
        try:
            os.environ["ENVIRONMENT"] = "production"
            os.environ["JWT_SECRET_KEY"] = "a-very-secure-production-secret-key-with-over-32-chars"
            os.environ["LUNA_ALLOWED_ORIGINS"] = "*"
            with self.assertRaises(ValueError) as ctx:
                Settings()
            self.assertIn("Wildcard '*' is prohibited", str(ctx.exception))
        finally:
            if old_env is not None:
                os.environ["ENVIRONMENT"] = old_env
            else:
                os.environ.pop("ENVIRONMENT", None)
            if old_origins is not None:
                os.environ["LUNA_ALLOWED_ORIGINS"] = old_origins
            else:
                os.environ.pop("LUNA_ALLOWED_ORIGINS", None)
            if old_key is not None:
                os.environ["JWT_SECRET_KEY"] = old_key
            else:
                os.environ.pop("JWT_SECRET_KEY", None)


if __name__ == "__main__":
    unittest.main()
