"""
LUNA Calendar Periods Backend Tests
===================================
Tests PostgreSQL persistence, automatic chronological cycle completion,
validation rules, editing, deletion, and strict cross-user isolation for /api/v1/periods.
"""

import unittest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.config import settings
from backend.app.core.limiter import limiter
from backend.app.db.database import get_session_factory, get_db
from backend.tests.db_guard import validate_test_database_url, truncate_test_tables


class TestLunaPeriodsAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        validate_test_database_url(settings.TEST_DATABASE_URL)
        cls.SessionFactory = get_session_factory(settings.TEST_DATABASE_URL)
        cls.engine = cls.SessionFactory.kw["bind"]

        def override_get_db():
            db = cls.SessionFactory()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls):
        app.dependency_overrides.clear()
        if hasattr(cls, "engine") and cls.engine:
            cls.engine.dispose()

    def setUp(self):
        limiter.reset()
        self.session = self.SessionFactory()
        truncate_test_tables(self.session)
        self.user_a_id, self.headers_a = self._register_and_login("period_a@example.com")
        self.user_b_id, self.headers_b = self._register_and_login("period_b@example.com")

    def tearDown(self):
        if hasattr(self, "session") and self.session:
            self.session.close()

    def _register_and_login(self, email: str):
        reg = self.client.post("/api/v1/auth/register", json={"email": email, "password": "Password123!"})
        self.assertEqual(reg.status_code, 201)
        user_id = reg.json()["id"]
        login = self.client.post("/api/v1/auth/login", json={"email": email, "password": "Password123!"})
        self.assertEqual(login.status_code, 200)
        token = login.json()["access_token"]
        return user_id, {"Authorization": f"Bearer {token}"}

    def test_01_single_period_persists_without_fabricating_cycle(self):
        res = self.client.post(
            "/api/v1/periods",
            headers=self.headers_a,
            json={"user_id": self.user_a_id, "start_date": "2026-10-01", "end_date": "2026-10-05"},
        )
        self.assertEqual(res.status_code, 201)
        body = res.json()
        self.assertEqual(len(body["periods"]), 1)
        self.assertEqual(body["periods"][0]["menses_length"], 5)
        self.assertEqual(len(body["cycles"]), 0)
        self.assertFalse(body["cycles_changed"])

        list_res = self.client.get(f"/api/v1/periods/{self.user_a_id}", headers=self.headers_a)
        self.assertEqual(list_res.status_code, 200)
        self.assertEqual(len(list_res.json()), 1)

    def test_02_two_periods_complete_cycle_and_edit_delete_sync(self):
        # Period 1: Oct 1 - Oct 5
        p1 = self.client.post(
            "/api/v1/periods",
            headers=self.headers_a,
            json={"user_id": self.user_a_id, "start_date": "2026-10-01", "end_date": "2026-10-05"},
        )
        self.assertEqual(p1.status_code, 201)

        # Period 2: Oct 29 - Nov 2 (28 days after Oct 1)
        p2 = self.client.post(
            "/api/v1/periods",
            headers=self.headers_a,
            json={"user_id": self.user_a_id, "start_date": "2026-10-29", "end_date": "2026-11-02"},
        )
        self.assertEqual(p2.status_code, 201)
        body = p2.json()
        self.assertEqual(len(body["periods"]), 2)
        self.assertTrue(body["cycles_changed"])
        self.assertEqual(len(body["cycles"]), 1)
        self.assertEqual(body["cycles"][0]["cycle_length"], 28.0)
        self.assertEqual(body["cycles"][0]["menses_length"], 5.0)
        self.assertEqual(body["cycles"][0]["cycle_number"], 1)

        period2_id = body["periods"][1]["id"]

        # Edit Period 2 start date to Oct 31 -> Cycle 1 updates to 30.0 days
        upd = self.client.put(
            f"/api/v1/periods/{period2_id}",
            headers=self.headers_a,
            json={"start_date": "2026-10-31", "end_date": "2026-11-03"},
        )
        self.assertEqual(upd.status_code, 200)
        upd_body = upd.json()
        self.assertEqual(upd_body["cycles"][0]["cycle_length"], 30.0)
        self.assertTrue(upd_body["cycles_changed"])

        # Delete Period 2 -> removes Cycle 1, leaves Period 1 intact
        deleted = self.client.delete(f"/api/v1/periods/{period2_id}", headers=self.headers_a)
        self.assertEqual(deleted.status_code, 200)
        del_body = deleted.json()
        self.assertEqual(len(del_body["periods"]), 1)
        self.assertEqual(len(del_body["cycles"]), 0)
        self.assertTrue(del_body["cycles_changed"])

    def test_03_overlap_and_duration_validation(self):
        self.client.post(
            "/api/v1/periods",
            headers=self.headers_a,
            json={"user_id": self.user_a_id, "start_date": "2026-10-01", "end_date": "2026-10-05"},
        )
        overlap = self.client.post(
            "/api/v1/periods",
            headers=self.headers_a,
            json={"user_id": self.user_a_id, "start_date": "2026-10-04", "end_date": "2026-10-08"},
        )
        self.assertEqual(overlap.status_code, 409)

        too_long = self.client.post(
            "/api/v1/periods",
            headers=self.headers_a,
            json={"user_id": self.user_a_id, "start_date": "2026-11-01", "end_date": "2026-11-20"},
        )
        self.assertEqual(too_long.status_code, 422)

    def test_04_cross_user_isolation(self):
        res = self.client.post(
            "/api/v1/periods",
            headers=self.headers_a,
            json={"user_id": self.user_a_id, "start_date": "2026-10-01", "end_date": "2026-10-05"},
        )
        period_id = res.json()["periods"][0]["id"]

        self.assertEqual(self.client.get(f"/api/v1/periods/{self.user_a_id}", headers=self.headers_b).status_code, 403)
        self.assertEqual(
            self.client.post(
                "/api/v1/periods",
                headers=self.headers_b,
                json={"user_id": self.user_a_id, "start_date": "2026-11-01", "end_date": "2026-11-05"},
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.put(
                f"/api/v1/periods/{period_id}",
                headers=self.headers_b,
                json={"start_date": "2026-10-02", "end_date": "2026-10-06"},
            ).status_code,
            403,
        )
        self.assertEqual(self.client.delete(f"/api/v1/periods/{period_id}", headers=self.headers_b).status_code, 403)


if __name__ == "__main__":
    unittest.main()
