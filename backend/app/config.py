"""
LUNA Backend Configuration
==========================
Application configuration loaded from environment variables with safe defaults
and production-mode secret validation.
"""

import os
import logging
from typing import List, Optional

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

logger = logging.getLogger("luna.config")

INSECURE_DEV_SECRET = "luna-insecure-dev-secret-key-change-in-production-minimum-32-chars"


class Settings:
    def __init__(self) -> None:
        self.PROJECT_NAME: str = os.getenv("PROJECT_NAME", "LUNA Menstrual Cycle Prediction Backend")
        self.API_V1_STR: str = "/api/v1"

        # Environment configuration: support both ENVIRONMENT and APP_ENV
        env_raw = os.getenv("ENVIRONMENT") or os.getenv("APP_ENV") or "development"
        self.ENVIRONMENT: str = env_raw.strip().lower()

        # Allowed CORS origins
        # Default to Vite development server URLs, avoiding allow_origins=["*"]
        _default_origins = "http://localhost:5173,http://127.0.0.1:5173"
        raw_origins = os.getenv("CORS_ORIGINS") or os.getenv("LUNA_ALLOWED_ORIGINS", _default_origins)
        self.ALLOWED_ORIGINS: List[str] = [
            origin.strip()
            for origin in raw_origins.split(",")
            if origin.strip()
        ]

        # Database connection URLs (normalize postgres:// and postgresql:// to postgresql+psycopg://)
        db_url_raw = os.getenv(
            "DATABASE_URL",
            "postgresql+psycopg://postgres:password@127.0.0.1:5432/luna_db",
        )
        if db_url_raw.startswith("postgres://"):
            db_url_raw = "postgresql+psycopg://" + db_url_raw[len("postgres://"):]
        elif db_url_raw.startswith("postgresql://") and not db_url_raw.startswith("postgresql+"):
            db_url_raw = "postgresql+psycopg://" + db_url_raw[len("postgresql://"):]
        self.DATABASE_URL: str = db_url_raw

        test_db_url_raw = os.getenv(
            "TEST_DATABASE_URL",
            "postgresql+psycopg://postgres:password@127.0.0.1:5432/luna_test",
        )
        if test_db_url_raw.startswith("postgres://"):
            test_db_url_raw = "postgresql+psycopg://" + test_db_url_raw[len("postgres://"):]
        elif test_db_url_raw.startswith("postgresql://") and not test_db_url_raw.startswith("postgresql+"):
            test_db_url_raw = "postgresql+psycopg://" + test_db_url_raw[len("postgresql://"):]
        self.TEST_DATABASE_URL: str = test_db_url_raw

        # JWT Authentication & Session Configuration (support both JWT_SECRET and JWT_SECRET_KEY)
        self.JWT_SECRET_KEY: str = (
            os.getenv("JWT_SECRET")
            or os.getenv("JWT_SECRET_KEY")
            or INSECURE_DEV_SECRET
        )
        self.JWT_ALGORITHM: str = os.getenv("JWT_ALGORITHM", "HS256")
        self.ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))
        self.REFRESH_TOKEN_EXPIRE_DAYS: int = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))
        
        # Cookie Security Settings
        self.COOKIE_SECURE: bool = os.getenv("COOKIE_SECURE", "false").lower() in ("true", "1") or self.is_production
        self.COOKIE_SAMESITE: str = os.getenv("COOKIE_SAMESITE", "lax").lower()

        # Rate Limiting Configuration (supports Redis or fallback to in-memory)
        self.REDIS_URL: Optional[str] = os.getenv("REDIS_URL", None)
        self.RATE_LIMIT_LOGIN: str = os.getenv("RATE_LIMIT_LOGIN", "5/minute")
        self.RATE_LIMIT_REGISTER: str = os.getenv("RATE_LIMIT_REGISTER", "3/minute")
        _default_trusted_proxies = "127.0.0.1,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,::1"
        self.TRUSTED_PROXIES: str = os.getenv("TRUSTED_PROXIES", _default_trusted_proxies)

        # Connection Pool Settings
        self.DB_POOL_SIZE: int = int(os.getenv("DB_POOL_SIZE", "5"))
        self.DB_MAX_OVERFLOW: int = int(os.getenv("DB_MAX_OVERFLOW", "10"))
        self.DB_POOL_RECYCLE: int = int(os.getenv("DB_POOL_RECYCLE", "1800"))

        # Validate production requirements immediately
        self.validate_configuration()

    @property
    def is_production(self) -> bool:
        """Check whether running in production environment."""
        return self.ENVIRONMENT in ("production", "prod")

    @property
    def is_development(self) -> bool:
        """Check whether running in development environment."""
        return self.ENVIRONMENT in ("development", "dev")

    @property
    def is_testing(self) -> bool:
        """Check whether running in test environment."""
        return self.ENVIRONMENT in ("test", "testing")

    def validate_configuration(self) -> None:
        """
        Validate security requirements. In production mode, fail fast if secrets
        are missing, weak, or using known development defaults.
        """
        if self.is_production:
            if not self.JWT_SECRET_KEY or self.JWT_SECRET_KEY == INSECURE_DEV_SECRET:
                raise ValueError(
                    "Production configuration error: JWT_SECRET_KEY must be explicitly set "
                    "and cannot use the default development secret."
                )
            if len(self.JWT_SECRET_KEY) < 32:
                raise ValueError(
                    "Production configuration error: JWT_SECRET_KEY must be at least 32 characters long."
                )
            if "*" in self.ALLOWED_ORIGINS:
                raise ValueError(
                    "Production configuration error: Wildcard '*' is prohibited in LUNA_ALLOWED_ORIGINS."
                )


settings = Settings()
