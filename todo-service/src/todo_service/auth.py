"""Server-side authentication for state-changing operations.

Authorization is always enforced here, on the server — the CLI (or any other
client) cannot bypass it. Write operations require a valid ``Authorization:
Bearer <token>`` header whose token matches one configured via the environment.
Missing/invalid credentials yield ``401`` with a ``WWW-Authenticate: Bearer``
header, and no token value is ever logged or echoed back.
"""

from __future__ import annotations

import logging

from fastapi import Request, status

from .errors import APIError, ERROR_UNAUTHORIZED
from .settings import Settings

logger = logging.getLogger("todo_service")

_WWW_AUTH = {"WWW-Authenticate": "Bearer"}


def _extract_bearer(header: str | None) -> str | None:
    """Return the token from a well-formed ``Bearer <token>`` header, else None."""
    if not header:
        return None
    parts = header.split(" ", 1)
    if len(parts) != 2:
        return None
    scheme, token = parts[0].strip(), parts[1].strip()
    if scheme.lower() != "bearer" or not token:
        return None
    return token


def require_auth(request: Request) -> None:
    """FastAPI dependency: authenticate a state-changing request.

    Raises :class:`APIError` (401) on any missing/malformed/invalid credential.
    The request body is never read here, so a rejected write performs no state
    change.
    """
    settings: Settings = request.app.state.settings

    token = _extract_bearer(request.headers.get("Authorization"))
    if not settings.is_valid_token(token):
        # Log only metadata about the failure — never the presented token.
        logger.warning(
            "Rejected unauthenticated %s %s", request.method, request.url.path
        )
        raise APIError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code=ERROR_UNAUTHORIZED,
            message="Valid credentials are required for this operation.",
            headers=dict(_WWW_AUTH),
        )


__all__ = ["require_auth"]
