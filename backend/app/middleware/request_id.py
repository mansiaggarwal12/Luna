"""
LUNA Request ID Correlation Middleware
======================================
Extracts or generates an X-Request-ID correlation header for every incoming HTTP request,
attaches it to request state, provides ContextVar propagation for structured loggers,
and reflects the header in all responses.
"""

import uuid
import contextvars
from typing import Optional
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

# ContextVar for request ID correlation across async tasks and loggers
request_id_ctx: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar(
    "request_id_ctx", default=None
)


def get_current_request_id() -> Optional[str]:
    """Retrieve the correlation request ID for the current context."""
    return request_id_ctx.get()


class RequestIdMiddleware(BaseHTTPMiddleware):
    """
    Middleware ensuring every HTTP request and response possesses a correlated X-Request-ID.
    """

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        # Check incoming header or generate a new 32-character hexadecimal UUID
        incoming_id = request.headers.get("X-Request-ID")
        if incoming_id and len(incoming_id.strip()) > 0:
            # Sanitize header (alphanumeric and dashes, max 64 chars)
            request_id = "".join(c for c in incoming_id if c.isalnum() or c in "-_")[:64]
            if not request_id:
                request_id = uuid.uuid4().hex
        else:
            request_id = uuid.uuid4().hex

        # Set in request state and contextvar
        request.state.request_id = request_id
        token = request_id_ctx.set(request_id)

        try:
            response = await call_next(request)
            response.headers["X-Request-ID"] = request_id
            return response
        finally:
            request_id_ctx.reset(token)
