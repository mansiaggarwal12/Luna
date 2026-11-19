"""
LUNA Shared Rate Limiter
========================
Provides distributed-ready IP/User rate limiting via SlowAPI with Redis
storage URI support, transparent in-memory fallback, and cloud reverse-proxy
IP extraction (e.g. Render, Nginx, Cloudflare).
"""

from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from fastapi import Request
from fastapi.responses import JSONResponse

from backend.app.config import settings


def get_client_ip(request: Request) -> str:
    """
    Extract original client IP address respecting cloud reverse proxy headers
    (X-Forwarded-For, X-Real-IP) with fallback to request.client.host.
    """
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        # First IP in comma-separated chain is the original client IP
        client_ip = forwarded_for.split(",")[0].strip()
        if client_ip:
            return client_ip

    real_ip = request.headers.get("X-Real-IP")
    if real_ip:
        client_ip = real_ip.strip()
        if client_ip:
            return client_ip

    if request.client and request.client.host:
        return request.client.host

    return "127.0.0.1"


# Initialize limiter with cloud reverse-proxy-aware client IP extractor
limiter = Limiter(
    key_func=get_client_ip,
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
