"""
LUNA Test Database Guard Unit Tests
===================================
Verifies that database safety guards accurately detect unsafe database targets,
prevent table truncation on non-test databases, and mask sensitive credentials.
Requires zero database connections.
"""

import unittest
from unittest.mock import MagicMock
from backend.tests.db_guard import (
    validate_test_database_url,
    mask_database_url,
    get_database_name_from_url,
    truncate_test_tables,
    DEV_DB_NAME,
    REQUIRED_TEST_DB_NAME,
)
from backend.app.config import settings


class TestDatabaseGuard(unittest.TestCase):
    def test_01_reject_empty_test_database_url(self):
        """Guard rejects empty or None test database URLs."""
        with self.assertRaises(ValueError) as ctx:
            validate_test_database_url("")
        self.assertIn("missing or empty", str(ctx.exception))

        with self.assertRaises(ValueError) as ctx:
            validate_test_database_url("   ")
        self.assertIn("missing or empty", str(ctx.exception))

    def test_02_reject_development_database_url(self):
        """Guard strictly rejects URLs targeting luna_db."""
        unsafe_url = "postgresql+psycopg://postgres:secret123@127.0.0.1:5432/luna_db"
        with self.assertRaises(RuntimeError) as ctx:
            validate_test_database_url(unsafe_url)
        self.assertIn("targets development database 'luna_db'", str(ctx.exception))
        # Confirm password is never leaked in the exception
        self.assertNotIn("secret123", str(ctx.exception))

    def test_03_reject_non_test_database_names(self):
        """Guard rejects database names other than luna_test."""
        unsafe_url = "postgresql+psycopg://postgres:secret123@127.0.0.1:5432/production_db"
        with self.assertRaises(RuntimeError) as ctx:
            validate_test_database_url(unsafe_url)
        self.assertIn("Test database must be 'luna_test', but found 'production_db'", str(ctx.exception))
        self.assertNotIn("secret123", str(ctx.exception))

    def test_04_accept_valid_luna_test_url(self):
        """Guard accepts valid luna_test URLs."""
        safe_url = "postgresql+psycopg://postgres:secret123@127.0.0.1:5432/luna_test"
        result = validate_test_database_url(safe_url)
        self.assertEqual(result, safe_url)

    def test_05_mask_database_url(self):
        """Credentials are safely masked in connection strings."""
        url = "postgresql+psycopg://user:super_secret_pw@localhost:5432/luna_test"
        masked = mask_database_url(url)
        self.assertNotIn("super_secret_pw", masked)
        self.assertIn("luna_test", masked)

    def test_06_get_database_name(self):
        """Database name is extracted safely without credentials."""
        url = "postgresql+psycopg://user:super_secret_pw@localhost:5432/luna_test"
        db_name = get_database_name_from_url(url)
        self.assertEqual(db_name, "luna_test")

    def test_07_truncate_rejects_development_database(self):
        """truncate_test_tables aborts immediately if session is bound to luna_db."""
        mock_session = MagicMock()
        mock_bind = MagicMock()
        mock_url = MagicMock()
        mock_url.database = "luna_db"
        mock_bind.url = mock_url
        mock_session.get_bind.return_value = mock_bind

        with self.assertRaises(RuntimeError) as ctx:
            truncate_test_tables(mock_session)
        self.assertIn("Attempted to truncate tables on database 'luna_db'", str(ctx.exception))
        self.assertFalse(mock_session.query.called)
        self.assertFalse(mock_session.commit.called)

    def test_08_truncate_rejects_unknown_database(self):
        """truncate_test_tables aborts immediately if database is not luna_test."""
        mock_session = MagicMock()
        mock_bind = MagicMock()
        mock_url = MagicMock()
        mock_url.database = "some_random_db"
        mock_bind.url = mock_url
        mock_session.get_bind.return_value = mock_bind

        with self.assertRaises(RuntimeError) as ctx:
            truncate_test_tables(mock_session)
        self.assertIn("Attempted to truncate tables on database 'some_random_db'", str(ctx.exception))
        self.assertFalse(mock_session.query.called)

    def test_09_truncate_succeeds_on_luna_test(self):
        """truncate_test_tables performs deletes and commit on luna_test."""
        mock_session = MagicMock()
        mock_bind = MagicMock()
        mock_url = MagicMock()
        mock_url.database = "luna_test"
        mock_bind.url = mock_url
        mock_session.get_bind.return_value = mock_bind

        truncate_test_tables(mock_session)
        self.assertEqual(mock_session.query.call_count, 6)
        self.assertTrue(mock_session.commit.called)


if __name__ == "__main__":
    unittest.main()

