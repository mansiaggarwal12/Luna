"""
LUNA SQLAlchemy Declarative Base
================================
Base class for modern SQLAlchemy 2.x declarative models with standard UUID and UTC timestamp helpers.
"""

import uuid
from datetime import datetime, timezone
from sqlalchemy import DateTime
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID


def utc_now() -> datetime:
    """Return timezone-aware current UTC datetime."""
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    """Declarative base class for all LUNA database models."""
    pass


class TimestampMixin:
    """Standard audit timestamps for persistence models."""
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
