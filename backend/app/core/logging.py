"""
LUNA Structured Operational Logging
===================================
Configures structured application logging with request ID correlation, ISO timestamps,
and privacy sanitization filters that strictly scrub secrets, passwords, and tokens.
"""

import re
import logging
import sys
from datetime import datetime, timezone
from typing import Any, Dict

from backend.app.middleware.request_id import get_current_request_id

# Regex patterns for sensitive credentials that must NEVER appear in logs
SENSITIVE_PATTERNS = [
    (re.compile(r'(password["\']?\s*[:=]\s*["\'])([^"\']+)(["\'])', re.IGNORECASE), r'\1[REDACTED]\3'),
    (re.compile(r'(password_hash["\']?\s*[:=]\s*["\'])([^"\']+)(["\'])', re.IGNORECASE), r'\1[REDACTED]\3'),
    (re.compile(r'(bearer\s+)([A-Za-z0-9\-_]+\.[A-Za-z0-9\-_]+\.[A-Za-z0-9\-_]+)', re.IGNORECASE), r'\1[REDACTED_JWT]'),
    (re.compile(r'(jwt_secret_key["\']?\s*[:=]\s*["\'])([^"\']+)(["\'])', re.IGNORECASE), r'\1[REDACTED]\3'),
    (re.compile(r'(postgresql(?:\+psycopg)?://[^:]+:)([^@]+)(@)', re.IGNORECASE), r'\1[REDACTED]\3'),
]


class SensitiveDataFilter(logging.Filter):
    """
    Log filter that intercepts log records and scrubs any passwords, hashes,
    database credentials, or JWT tokens from the formatted message.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            msg = record.msg
            for pattern, replacement in SENSITIVE_PATTERNS:
                msg = pattern.sub(replacement, msg)
            record.msg = msg

        if record.args:
            # Also sanitize args if formatted with %
            if isinstance(record.args, dict):
                sanitized_args = {}
                for k, v in record.args.items():
                    if any(sensitive in k.lower() for sensitive in ("password", "secret", "token", "auth")):
                        sanitized_args[k] = "[REDACTED]"
                    else:
                        sanitized_args[k] = v
                record.args = sanitized_args
            elif isinstance(record.args, tuple):
                sanitized_list = []
                for v in record.args:
                    if isinstance(v, str):
                        s = v
                        for pattern, replacement in SENSITIVE_PATTERNS:
                            s = pattern.sub(replacement, s)
                        sanitized_list.append(s)
                    else:
                        sanitized_list.append(v)
                record.args = tuple(sanitized_list)

        return True


class StructuredFormatter(logging.Formatter):
    """
    Structured log formatter rendering ISO-8601 timestamps, log level, logger name,
    correlated X-Request-ID, and log message.
    """

    def format(self, record: logging.LogRecord) -> str:
        record.request_id = get_current_request_id() or "-"
        record.iso_timestamp = datetime.now(timezone.utc).isoformat()
        return super().format(record)


def setup_logging(log_level: str = "INFO") -> None:
    """
    Initialize structured logging for the LUNA application.
    """
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, log_level.upper(), logging.INFO))

    # Remove existing handlers to avoid duplicates
    for handler in list(root_logger.handlers):
        root_logger.removeHandler(handler)

    handler = logging.StreamHandler(sys.stdout)
    formatter = StructuredFormatter(
        fmt="%(iso_timestamp)s [%(levelname)s] [%(name)s] [req:%(request_id)s] %(message)s"
    )
    handler.setFormatter(formatter)
    handler.addFilter(SensitiveDataFilter())

    root_logger.addHandler(handler)

    # Set external noisier loggers to WARNING
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
