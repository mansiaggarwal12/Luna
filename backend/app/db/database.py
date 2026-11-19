"""
LUNA Database Engine & Session Management
=========================================
Configures SQLAlchemy connection pooling, session factories, and FastAPI dependencies.
Ensures lazy engine creation so that importing the application does not fail if the
database is offline during unit testing.
"""

from typing import Generator, Optional
from sqlalchemy import create_engine, Engine
from sqlalchemy.orm import sessionmaker, Session

from backend.app.config import settings

# Global cached engine and session factory
_engine: Optional[Engine] = None
_SessionFactory: Optional[sessionmaker] = None


def get_engine(database_url: Optional[str] = None) -> Engine:
    """
    Get or lazily initialize the SQLAlchemy engine.

    Args:
        database_url: Optional override database connection string.

    Returns:
        Configured SQLAlchemy Engine instance.
    """
    global _engine
    target_url = database_url or settings.DATABASE_URL

    if database_url is not None:
        # Separate engine for custom or test URLs
        return create_engine(
            target_url,
            pool_pre_ping=True,
            pool_size=settings.DB_POOL_SIZE,
            max_overflow=settings.DB_MAX_OVERFLOW,
            pool_recycle=settings.DB_POOL_RECYCLE,
        )

    if _engine is None:
        _engine = create_engine(
            target_url,
            pool_pre_ping=True,
            pool_size=settings.DB_POOL_SIZE,
            max_overflow=settings.DB_MAX_OVERFLOW,
            pool_recycle=settings.DB_POOL_RECYCLE,
        )
    return _engine


def get_session_factory(database_url: Optional[str] = None) -> sessionmaker:
    """
    Get or lazily initialize the sessionmaker factory.
    """
    global _SessionFactory
    if database_url is not None:
        engine = get_engine(database_url)
        return sessionmaker(autocommit=False, autoflush=False, expire_on_commit=False, bind=engine)

    if _SessionFactory is None:
        engine = get_engine()
        _SessionFactory = sessionmaker(
            autocommit=False,
            autoflush=False,
            expire_on_commit=False,
            bind=engine,
        )
    return _SessionFactory


def get_db() -> Generator[Session, None, None]:
    """
    FastAPI request-scoped database session dependency.
    Yields an active database session and ensures it is properly closed on completion.
    """
    factory = get_session_factory()
    db: Session = factory()
    try:
        yield db
    finally:
        db.close()
