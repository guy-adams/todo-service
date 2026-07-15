"""Consistent, safe error envelope and exception handlers.

Every error the client can observe is shaped as::

    {"error": "<stable_code>", "message": "<human readable>"}

Internal details and stack traces are never included in a response body; unhandled
exceptions are logged server-side and surface as a generic 500 envelope.
"""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("todo_service")

# Stable error codes (part of the public contract).
ERROR_VALIDATION = "validation_error"
ERROR_UNAUTHORIZED = "unauthorized"
ERROR_NOT_FOUND = "not_found"
ERROR_PAYLOAD_TOO_LARGE = "payload_too_large"
ERROR_METHOD_NOT_ALLOWED = "method_not_allowed"
ERROR_INTERNAL = "internal_error"

# Map HTTP status -> stable error code for HTTPException-derived responses.
_STATUS_TO_CODE = {
    status.HTTP_400_BAD_REQUEST: ERROR_VALIDATION,
    status.HTTP_401_UNAUTHORIZED: ERROR_UNAUTHORIZED,
    status.HTTP_404_NOT_FOUND: ERROR_NOT_FOUND,
    status.HTTP_405_METHOD_NOT_ALLOWED: ERROR_METHOD_NOT_ALLOWED,
    413: ERROR_PAYLOAD_TOO_LARGE,  # Content Too Large
}


class APIError(Exception):
    """Application error carrying a stable code, HTTP status, and safe message."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.headers = headers or {}


def error_response(
    status_code: int,
    code: str,
    message: str,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    """Build a JSONResponse carrying the standard error envelope."""
    return JSONResponse(
        status_code=status_code,
        content={"error": code, "message": message},
        headers=headers,
    )


def _summarize_validation(exc: RequestValidationError) -> str:
    """Produce a safe, generic validation message.

    We surface which fields failed (never the offending values, which may be
    attacker-controlled or sensitive) so the client can correct the request.
    """
    fields: list[str] = []
    for err in exc.errors():
        loc = [str(p) for p in err.get("loc", []) if p not in ("body", "query")]
        if loc:
            fields.append(".".join(loc))
    if fields:
        unique = sorted(dict.fromkeys(fields))
        return "Request validation failed for: " + ", ".join(unique)
    return "Request validation failed."


def register_error_handlers(app: FastAPI) -> None:
    """Attach handlers that normalise every error into the safe envelope."""

    @app.exception_handler(APIError)
    async def _handle_api_error(_: Request, exc: APIError) -> JSONResponse:
        return error_response(exc.status_code, exc.code, exc.message, exc.headers)

    @app.exception_handler(RequestValidationError)
    async def _handle_validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        # Invalid input is a client error: 400, never 422 or 5xx.
        return error_response(
            status.HTTP_400_BAD_REQUEST,
            ERROR_VALIDATION,
            _summarize_validation(exc),
        )

    @app.exception_handler(StarletteHTTPException)
    async def _handle_http_exception(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = _STATUS_TO_CODE.get(exc.status_code, ERROR_INTERNAL)
        # Only trust the detail text for known client-facing statuses.
        if isinstance(exc.detail, str) and exc.status_code < 500:
            message = exc.detail
        else:
            message = "An error occurred."
        headers = dict(exc.headers or {})
        return error_response(exc.status_code, code, message, headers)

    @app.exception_handler(Exception)
    async def _handle_unexpected(_: Request, exc: Exception) -> JSONResponse:
        # Log the real error server-side; never leak it to the client.
        logger.exception("Unhandled server error: %s", type(exc).__name__)
        return error_response(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            ERROR_INTERNAL,
            "An internal server error occurred.",
        )


__all__ = [
    "APIError",
    "error_response",
    "register_error_handlers",
    "ERROR_VALIDATION",
    "ERROR_UNAUTHORIZED",
    "ERROR_NOT_FOUND",
    "ERROR_PAYLOAD_TOO_LARGE",
    "ERROR_INTERNAL",
]
