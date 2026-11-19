"""
LUNA Health & Readiness Routes
==============================
Application liveness and readiness check endpoints.
- Liveness (/health): verifies the process is responsive.
- Readiness (/health/ready, /ready): verifies PostgreSQL connectivity.
Strictly does NOT perform ML inference, retrain models, or expose database credentials.
"""

import logging
from typing import Optional
from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.db.database import get_db

logger = logging.getLogger("luna.health")
router = APIRouter(tags=["Health"])


class HealthResponse(BaseModel):
    status: str = Field(..., description="Service liveness status.", examples=["ok"])


class ReadinessResponse(BaseModel):
    status: str = Field(..., description="Service readiness status.", examples=["ready"])
    database: str = Field(..., description="Database connectivity state.", examples=["connected"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Application Liveness Check",
    description="Returns service status 'ok' to verify application liveness. Does not execute ML inference or database queries.",
)
def get_health() -> HealthResponse:
    """Liveness probe confirming the FastAPI application process is running."""
    return HealthResponse(status="ok")


@router.get(
    "/health/ready",
    response_model=ReadinessResponse,
    responses={
        200: {"description": "Service is ready and database is reachable."},
        503: {"description": "Service is not ready; database unreachable."},
    },
    summary="Application Readiness Probe",
    description="Verifies that critical dependencies (PostgreSQL database) are reachable via SELECT 1.",
)
@router.get(
    "/ready",
    response_model=ReadinessResponse,
    include_in_schema=False,
)
def get_readiness(db: Session = Depends(get_db)):
    """
    Readiness probe validating database connectivity.
    Returns 200 OK when the database responds, or 503 Service Unavailable on failure.
    """
    try:
        db.execute(text("SELECT 1"))
        return ReadinessResponse(status="ready", database="connected")
    except Exception as exc:
        logger.warning("Database readiness check failed: %s", type(exc).__name__)
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "not_ready", "database": "disconnected"},
        )
