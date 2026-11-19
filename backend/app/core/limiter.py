"""
LUNA Shared Rate Limiter
========================
Provides distributed-ready IP/User rate limiting via SlowAPI with Redis
storage URI support and transparent in-memory fallback.
"""

from slowapi import Limiter
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from fastapi import Request
from fastapi.responses import JSONResponse

from backend.app.config import settings

# Initialize limiter with optional shared Redis backend or local memory
limiter = Limiter(
    key_func=get_remote_address,
    storage_uri=settings.REDIS_URL if settings.REDIS_URL else "memory://",
    default_limits=[],
)


def rate_limit_exceeded_handler(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    """
    Standard HTTP 429 response formatter with Retry-After header.
    """
    req_id = getattr(request.state, "request_id", None)
    headers = {"Retry-After": str(exc.detail.split()[-1]) if exc.detail else "60"}
    if req_id:
        headers["X-Request-ID"] = req_id

    return JSONResponse(
        status_code=429,
        content={
            "detail": "Rate limit exceeded. Too many requests, please slow down.",
            "error": "too_many_requests",
        },
        headers=headers,
    )
