"""
LUNA Test Database Safety Guard
===============================
Enforces strict test database isolation to protect development (luna_db)
and production databases from accidental modification, truncation, or pollution.

Guarantees:
1. TEST_DATABASE_URL must be explicitly provided.
2. TEST_DATABASE_URL must never target or resolve to 'luna_db'.
3. TEST_DATABASE_URL must strictly target 'luna_test'.
4. Credentials and passwords are masked from all logs and error messages.
5. Table truncation is strictly confined to 'luna_test'.
"""

import os
from typing import Optional
from sqlalchemy.engine.url import make_url, URL
from sqlalchemy.orm import Session

from backend.app.config import settings
from backend.app.db.models import User, Cycle, Prediction, PredictionFeedback, RefreshToken

DEV_DB_NAME = "luna_db"
REQUIRED_TEST_DB_NAME = "luna_test"


def mask_database_url(url_str: str) -> str:
    """Safely render a database URL with passwords masked."""
    if not url_str:
        return "<empty>"
    try:
        parsed = make_url(url_str)
        return parsed.render_as_string(hide_password=True)
    except Exception:
        return "<invalid-database-url>"


def get_database_name_from_url(url_str: str) -> Optional[str]:
    """Extract database name safely without leaking credentials."""
    if not url_str:
        return None
    try:
        parsed = make_url(url_str)
        return parsed.database
    except Exception:
        return None


def validate_test_database_url(test_db_url: Optional[str] = None) -> str:
    """
    Validate that the test database URL strictly targets the isolated test database
    (luna_test) and never targets the development database (luna_db).

    Args:
        test_db_url: The connection string to validate. If None, uses settings.TEST_DATABASE_URL.

    Returns:
        The validated test database URL string.

    Raises:
        ValueError: If test_db_url is missing, empty, or unparseable.
        RuntimeError: If test_db_url targets luna_db or any database other than luna_test.
    """
    url_to_check = test_db_url if test_db_url is not None else settings.TEST_DATABASE_URL

    if not url_to_check or not str(url_to_check).strip():
        raise ValueError(
            "CRITICAL SAFETY VIOLATION: TEST_DATABASE_URL is missing or empty. "
            "Tests requiring a database must configure an isolated test database."
        )

    try:
        parsed = make_url(url_to_check)
    except Exception as exc:
        raise ValueError(f"CRITICAL SAFETY VIOLATION: Failed to parse test database URL: {type(exc).__name__}") from None

    target_db = parsed.database
    if not target_db:
        raise ValueError(
            "CRITICAL SAFETY VIOLATION: TEST_DATABASE_URL does not specify a database name."
        )

    # Check for targeting development database
    if target_db.lower() == DEV_DB_NAME.lower():
        raise RuntimeError(
            f"CRITICAL SAFETY VIOLATION: Test database URL targets development database '{DEV_DB_NAME}'. "
            f"Tests must NEVER run against '{DEV_DB_NAME}'!"
        )

    # Check against settings.DATABASE_URL
    try:
        dev_parsed = make_url(settings.DATABASE_URL)
        if (
            dev_parsed.database
            and target_db.lower() == dev_parsed.database.lower()
            and parsed.host == dev_parsed.host
            and parsed.port == dev_parsed.port
        ):
            raise RuntimeError(
                f"CRITICAL SAFETY VIOLATION: Test database URL resolves to the same database "
                f"('{target_db}') as settings.DATABASE_URL on {parsed.host}:{parsed.port}."
            )
    except Exception as exc:
        if isinstance(exc, RuntimeError):
            raise

    # Enforce strictly required test database name
    if target_db.lower() != REQUIRED_TEST_DB_NAME.lower():
        raise RuntimeError(
            f"CRITICAL SAFETY VIOLATION: Test database must be '{REQUIRED_TEST_DB_NAME}', "
            f"but found '{target_db}'."
        )

    return url_to_check


def truncate_test_tables(session: Session) -> None:
    """
    Safely clean test tables in reverse dependency order.
    Strictly verifies the active session is connected to 'luna_test' before executing deletes.

    Raises:
        RuntimeError: If session is connected to any database other than 'luna_test'.
    """
    bind = session.get_bind()
    db_name = None
    if bind is not None and hasattr(bind, "url") and bind.url:
        db_name = bind.url.database

    if db_name != REQUIRED_TEST_DB_NAME:
        raise RuntimeError(
            f"CRITICAL SAFETY VIOLATION: Attempted to truncate tables on database '{db_name}'. "
            f"Table truncation is strictly prohibited on any database other than '{REQUIRED_TEST_DB_NAME}'!"
        )

    from backend.app.db.models.period_log import PeriodLog
    session.query(RefreshToken).delete()
    session.query(PredictionFeedback).delete()
    session.query(Prediction).delete()
    session.query(PeriodLog).delete()
    session.query(Cycle).delete()
    session.query(User).delete()
    session.commit()

