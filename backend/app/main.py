"""
LUNA FastAPI Application Entry Point
====================================
Main application assembly configuring routes, CORS middleware, request ID correlation,
structured operational logging, custom exception handlers, and OpenAPI documentation
for the LUNA Menstrual Cycle Prediction Backend.
"""

from pathlib import Path
import time
import logging
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from slowapi.errors import RateLimitExceeded
from backend.app.core.limiter import limiter, rate_limit_exceeded_handler
from backend.app.config import settings
from backend.app.core.logging import setup_logging
from backend.app.middleware.request_id import RequestIdMiddleware, get_current_request_id
from backend.app.api.routes.health import router as health_router
from backend.app.api.routes.cycles import router as cycles_router
from backend.app.api.routes.periods import router as periods_router
from backend.app.api.routes.predictions import router as predictions_router
from backend.app.api.routes.auth import router as auth_router
from backend.app.api.routes.evaluation import router as evaluation_router
from backend.app.services.exceptions import (
    UserNotFoundError,
    PredictionNotFoundError,
    DuplicateCycleError,
    DuplicateFeedbackError,
    FeedbackNotFoundError,
    OwnershipError,
    CycleNotFoundError,
    PeriodNotFoundError,
    PeriodOverlapError,
)
from ml.validation import ValidationError

# Initialize structured logging on import
setup_logging()
logger = logging.getLogger("luna.backend")

app = FastAPI(
    title=settings.PROJECT_NAME,
    description=(
        "Production-facing REST API exposing the frozen LUNA menstrual-cycle prediction engine. "
        "Integrates validated models from Experiments 00–10 (shrinkage, conformal uncertainty intervals, "
        "and coherence-constrained joint regions). Predictions are statistical estimates for personal "
        "tracking only and are not intended for clinical diagnosis, contraception, or fertility guarantees."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# Attach SlowAPI rate limiter to application state
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)

# ──────────────────────────────────────────────────────────────────────────────
# Middleware Pipeline
# ──────────────────────────────────────────────────────────────────────────────
# 1. Request ID Correlation Middleware (outermost, sets state.request_id & X-Request-ID)
app.add_middleware(RequestIdMiddleware)

# 2. CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID"],
)


# 3. HTTP Request Operational Logging Middleware
@app.middleware("http")
async def log_requests(request: Request, call_next):
    start_time = time.perf_counter()
    request_id = getattr(request.state, "request_id", None) or get_current_request_id() or "-"

    response = await call_next(request)

    latency_ms = round((time.perf_counter() - start_time) * 1000, 2)
    # Exclude high-frequency health checks from verbose logging
    if not request.url.path.startswith("/health"):
        logger.info(
            "%s %s -> %d (%.2fms)",
            request.method,
            request.url.path,
            response.status_code,
            latency_ms,
        )

    return response


# ──────────────────────────────────────────────────────────────────────────────
# Exception Handlers
# ──────────────────────────────────────────────────────────────────────────────
def _get_headers(request: Request) -> dict:
    req_id = getattr(request.state, "request_id", None) or get_current_request_id()
    return {"X-Request-ID": req_id} if req_id else {}


@app.exception_handler(UserNotFoundError)
async def user_not_found_exception_handler(request: Request, exc: UserNotFoundError) -> JSONResponse:
    """Translate user not found domain exceptions into HTTP 404."""
    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content={"detail": str(exc)},
        headers=_get_headers(request),
    )


@app.exception_handler(PredictionNotFoundError)
async def prediction_not_found_exception_handler(
    request: Request, exc: PredictionNotFoundError
) -> JSONResponse:
    """Translate prediction not found or unauthorized access exceptions into HTTP 404."""
    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content={"detail": str(exc)},
        headers=_get_headers(request),
    )


@app.exception_handler(DuplicateCycleError)
async def duplicate_cycle_exception_handler(
    request: Request, exc: DuplicateCycleError
) -> JSONResponse:
    """Translate duplicate cycle number exceptions into HTTP 409 Conflict."""
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={"detail": str(exc)},
        headers=_get_headers(request),
    )


@app.exception_handler(CycleNotFoundError)
async def cycle_not_found_exception_handler(
    request: Request, exc: CycleNotFoundError
) -> JSONResponse:
    """Translate cycle not found exceptions into HTTP 404 Not Found."""
    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content={"detail": str(exc)},
        headers=_get_headers(request),
    )


@app.exception_handler(DuplicateFeedbackError)
async def duplicate_feedback_exception_handler(
    request: Request, exc: DuplicateFeedbackError
) -> JSONResponse:
    """Translate duplicate feedback submission exceptions into HTTP 409 Conflict."""
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={"detail": str(exc)},
        headers=_get_headers(request),
    )


@app.exception_handler(FeedbackNotFoundError)
async def feedback_not_found_exception_handler(
    request: Request, exc: FeedbackNotFoundError
) -> JSONResponse:
    """Translate feedback not found exceptions into HTTP 404 Not Found."""
    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content={"detail": str(exc)},
        headers=_get_headers(request),
    )


@app.exception_handler(PeriodNotFoundError)
async def period_not_found_exception_handler(
    request: Request, exc: PeriodNotFoundError
) -> JSONResponse:
    """Translate missing period log exceptions into HTTP 404 Not Found."""
    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content={"detail": str(exc)},
        headers=_get_headers(request),
    )


@app.exception_handler(PeriodOverlapError)
async def period_overlap_exception_handler(
    request: Request, exc: PeriodOverlapError
) -> JSONResponse:
    """Translate overlapping period range exceptions into HTTP 409 Conflict."""
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={"detail": str(exc)},
        headers=_get_headers(request),
    )


@app.exception_handler(OwnershipError)
async def ownership_exception_handler(
    request: Request, exc: OwnershipError
) -> JSONResponse:
    """Translate unauthorized resource access/cross-user ownership exceptions into HTTP 403 Forbidden."""
    return JSONResponse(
        status_code=status.HTTP_403_FORBIDDEN,
        content={"detail": str(exc)},
        headers=_get_headers(request),
    )


@app.exception_handler(ValidationError)
async def ml_validation_exception_handler(request: Request, exc: ValidationError) -> JSONResponse:
    """
    Translate domain-level ML data-quality and consistency validation errors
    into structured HTTP 422 Unprocessable Entity responses.
    """
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": str(exc)},
        headers=_get_headers(request),
    )


@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """
    Catch unexpected internal errors and return generic HTTP 500 without leaking stack traces.
    Includes request ID correlation token for operational debugging.
    """
    req_id = getattr(request.state, "request_id", None) or get_current_request_id() or "-"
    logger.exception("Unhandled server exception: %s", exc)

    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "detail": "Internal prediction service error.",
            "request_id": req_id,
        },
        headers=_get_headers(request),
    )


# ──────────────────────────────────────────────────────────────────────────────
# Route Registration
# ──────────────────────────────────────────────────────────────────────────────
# Health and readiness endpoints: GET /health, GET /health/ready, GET /ready
app.include_router(health_router)

# Versioned API routes: /api/v1/auth, /api/v1/cycles, /api/v1/periods, /api/v1/predictions, /api/v1/evaluation
app.include_router(auth_router, prefix=settings.API_V1_STR)
app.include_router(cycles_router, prefix=settings.API_V1_STR)
app.include_router(periods_router, prefix=settings.API_V1_STR)
app.include_router(predictions_router, prefix=settings.API_V1_STR)
app.include_router(evaluation_router, prefix=settings.API_V1_STR)


# ──────────────────────────────────────────────────────────────────────────────
# Single-URL Production Frontend Serving (SPA)
# ──────────────────────────────────────────────────────────────────────────────
FRONTEND_DIST_DIR = (Path(__file__).resolve().parents[2] / "frontend_dist").resolve()

if (FRONTEND_DIST_DIR / "index.html").is_file():
    assets_dir = FRONTEND_DIST_DIR / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")

    _RESERVED_PREFIXES = ("api/", "health", "ready", "docs", "redoc", "openapi.json")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa(full_path: str):
        """Serve static frontend assets or fall back to index.html for client-side routes."""
        normalized = full_path.lstrip("/")
        if normalized == "api" or normalized.startswith(_RESERVED_PREFIXES):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")

        if normalized:
            candidate = (FRONTEND_DIST_DIR / normalized).resolve()
            if candidate.is_relative_to(FRONTEND_DIST_DIR) and candidate.is_file():
                return FileResponse(str(candidate))

        return FileResponse(str(FRONTEND_DIST_DIR / "index.html"))
