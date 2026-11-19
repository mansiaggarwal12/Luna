"""
LUNA Rate Limiter & Trusted Proxy Anti-Spoofing Tests
=====================================================
Validates that:
1. Untrusted clients cannot bypass rate limiting using spoofed X-Forwarded-For or X-Real-IP.
2. Legitimate reverse proxies (Render, Nginx) correctly resolve client IPs using right-to-left traversal.
3. Repeated login attempts from the same client are rate-limited with HTTP 429 and Retry-After.
4. Spoofed headers cannot reset or evade the login rate limit bucket.
"""

import unittest
from unittest.mock import MagicMock
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.config import settings
from backend.app.db.database import get_db
from backend.app.core.limiter import TrustedProxyResolver, get_client_ip, limiter


class TestRateLimiterAndProxySecurity(unittest.TestCase):

    def setUp(self):
        self.resolver = TrustedProxyResolver(
            "127.0.0.1,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,::1"
        )
        # Mock database session to prevent blocking on closed PostgreSQL socket
        def _mock_db():
            mock_session = MagicMock()
            mock_session.scalars.return_value.first.return_value = None
            yield mock_session

        app.dependency_overrides[get_db] = _mock_db
        self.client = TestClient(app, raise_server_exceptions=False)
        # Enable limiter explicitly for rate limiter testing and reset storage
        limiter.enabled = True
        limiter.reset()

    def tearDown(self):
        app.dependency_overrides.clear()
        limiter.reset()
        limiter.enabled = not settings.is_testing

    # ──────────────────────────────────────────────────────────────────────────
    # TrustedProxyResolver Unit Tests
    # ──────────────────────────────────────────────────────────────────────────
    def test_01_no_forwarding_headers(self):
        """Direct connection without forwarding headers returns direct peer IP."""
        mock_request = MagicMock()
        mock_request.client.host = "203.0.113.50"
        mock_request.headers = {}
        ip = self.resolver.get_client_ip(mock_request)
        self.assertEqual(ip, "203.0.113.50")

    def test_02_spoofed_forwarding_headers_from_untrusted_client(self):
        """Untrusted direct client attempting to spoof X-Forwarded-For is rejected."""
        mock_request = MagicMock()
        mock_request.client.host = "203.0.113.50"
        mock_request.headers = {"X-Forwarded-For": "8.8.8.8, 1.1.1.1"}
        ip = self.resolver.get_client_ip(mock_request)
        # Must return the direct peer IP, completely ignoring the spoofed headers
        self.assertEqual(ip, "203.0.113.50")

    def test_03_legitimate_proxy_forwarding(self):
        """Legitimate reverse proxy in 10.0.0.0/8 correctly forwards real client IP."""
        mock_request = MagicMock()
        mock_request.client.host = "10.0.1.20"  # Render internal proxy IP
        mock_request.headers = {"X-Forwarded-For": "198.51.100.25"}
        ip = self.resolver.get_client_ip(mock_request)
        self.assertEqual(ip, "198.51.100.25")

    def test_04_spoofed_header_through_trusted_proxy(self):
        """Client attempting to spoof header through trusted proxy is thwarted via right-to-left resolution."""
        mock_request = MagicMock()
        mock_request.client.host = "10.0.1.20"  # Render proxy
        # Attacker sent "8.8.8.8", proxy appended attacker's real IP "198.51.100.99"
        mock_request.headers = {"X-Forwarded-For": "8.8.8.8, 198.51.100.99"}
        ip = self.resolver.get_client_ip(mock_request)
        # Right-to-left traversal picks 198.51.100.99, ignoring 8.8.8.8
        self.assertEqual(ip, "198.51.100.99")

    def test_05_x_real_ip_from_trusted_proxy(self):
        """Trusted proxy providing X-Real-IP resolves correctly."""
        mock_request = MagicMock()
        mock_request.client.host = "172.18.0.5"  # Docker bridge network
        mock_request.headers = {"X-Real-IP": "198.51.100.77"}
        ip = self.resolver.get_client_ip(mock_request)
        self.assertEqual(ip, "198.51.100.77")

    def test_06_x_real_ip_ignored_from_untrusted_client(self):
        """Untrusted direct client providing X-Real-IP is ignored."""
        mock_request = MagicMock()
        mock_request.client.host = "203.0.113.99"
        mock_request.headers = {"X-Real-IP": "10.0.0.1"}
        ip = self.resolver.get_client_ip(mock_request)
        self.assertEqual(ip, "203.0.113.99")

    # ──────────────────────────────────────────────────────────────────────────
    # Live HTTP Rate Limiting Tests (Login Endpoint: 5/minute)
    # ──────────────────────────────────────────────────────────────────────────
    def test_07_repeated_login_attempts_exceed_rate_limit(self):
        """5 login attempts succeed (or fail auth); 6th attempt is blocked by HTTP 429."""
        payload = {"email": "attacker@example.com", "password": "WrongPassword1"}

        for i in range(5):
            res = self.client.post("/api/v1/auth/login", json=payload)
            # Should be 401 Unauthorized or 422, but NOT 429
            self.assertNotEqual(
                res.status_code, 429, f"Attempt {i+1} was unexpectedly rate limited"
            )

        # 6th attempt must be rejected with HTTP 429 Too Many Requests
        rate_limited_res = self.client.post("/api/v1/auth/login", json=payload)
        self.assertEqual(rate_limited_res.status_code, 429)
        self.assertIn("detail", rate_limited_res.json())
        self.assertIn("Retry-After", rate_limited_res.headers)

    def test_08_spoofed_headers_cannot_bypass_rate_limit(self):
        """Attacker changing X-Forwarded-For headers from untrusted connection cannot evade rate limit."""
        payload = {"email": "attacker@example.com", "password": "WrongPassword2"}

        for i in range(5):
            headers = {"X-Forwarded-For": f"198.51.100.{i+1}"}
            res = self.client.post("/api/v1/auth/login", json=payload, headers=headers)
            self.assertNotEqual(
                res.status_code, 429, f"Attempt {i+1} was unexpectedly rate limited"
            )

        # 6th attempt with yet another fake IP
        headers = {"X-Forwarded-For": "198.51.100.99"}
        rate_limited_res = self.client.post("/api/v1/auth/login", json=payload, headers=headers)
        # Because direct connection is from TestClient (localhost/untrusted), headers are ignored
        self.assertEqual(rate_limited_res.status_code, 429)


if __name__ == "__main__":
    unittest.main()
