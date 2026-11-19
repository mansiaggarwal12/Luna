"""
LUNA Shared Rate Limiter
========================
Provides distributed-ready IP/User rate limiting via SlowAPI with Redis
storage URI support, transparent in-memory fallback, and trusted reverse-proxy
IP extraction with strict anti-spoofing validation (e.g. Render, Nginx, Cloudflare).
"""

import ipaddress
from typing import List, Set
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from fastapi import Request
from fastapi.responses import JSONResponse

from backend.app.config import settings


class TrustedProxyResolver:
    """
    Safely resolves client IP addresses behind reverse proxies (Render, Cloudflare, etc.).
    Guarantees:
    1. Untrusted direct clients cannot spoof IP addresses using X-Forwarded-For or X-Real-IP.
    2. Legitimate proxy-forwarded requests extract the real client IP using right-to-left
       untrusted IP traversal.
    """

    def __init__(self, trusted_proxies_str: str) -> None:
        self.trusted_networks: List[ipaddress.IPv4Network | ipaddress.IPv6Network] = []
        self.trusted_ips: Set[ipaddress.IPv4Address | ipaddress.IPv6Address] = []
        self.always_trust: bool = trusted_proxies_str.strip() == "*"

        if not self.always_trust:
            for item in trusted_proxies_str.split(","):
                entry = item.strip()
                if not entry:
                    continue
                try:
                    if "/" in entry:
                        self.trusted_networks.append(ipaddress.ip_network(entry, strict=False))
                    else:
                        self.trusted_ips.append(ipaddress.ip_address(entry))
                except ValueError:
                    continue

    def is_trusted(self, ip_str: str) -> bool:
        if self.always_trust:
            return True
        if not ip_str:
            return False
        try:
            ip = ipaddress.ip_address(ip_str)
            if ip in self.trusted_ips:
                return True
            return any(ip in net for net in self.trusted_networks)
        except ValueError:
            return False

    def get_client_ip(self, request: Request) -> str:
        peer_ip = request.client.host if request.client and request.client.host else "127.0.0.1"

        # If the connecting peer is not in trusted proxies, ignore all forwarded headers
        if not self.is_trusted(peer_ip):
            return peer_ip

        # Peer is trusted: inspect X-Forwarded-For from right to left
        xff = request.headers.get("X-Forwarded-For")
        if xff:
            ips = [ip.strip() for ip in xff.split(",") if ip.strip()]
            for candidate in reversed(ips):
                if not self.is_trusted(candidate):
                    return candidate
            if ips:
                return ips[0]

        real_ip = request.headers.get("X-Real-IP")
        if real_ip:
            candidate = real_ip.strip()
            if candidate and not self.is_trusted(candidate):
                return candidate

        return peer_ip


# Global proxy resolver initialized from settings
proxy_resolver = TrustedProxyResolver(settings.TRUSTED_PROXIES)


def get_client_ip(request: Request) -> str:
    """Extract client IP safely avoiding spoofing attacks."""
    return proxy_resolver.get_client_ip(request)


# Initialize limiter with cloud reverse-proxy-aware client IP extractor
limiter = Limiter(
    key_func=get_client_ip,
    storage_uri=settings.REDIS_URL if settings.REDIS_URL else "memory://",
    default_limits=[],
    enabled=not settings.is_testing,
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
