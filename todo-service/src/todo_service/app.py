"""Application factory wiring together settings, store, routes, and error handling.

``create_app`` builds a fully configured FastAPI application. Each call creates a
fresh, isolated :class:`~todo_service.store.TodoStore`, which is what lets tests
run against independent app instances without leaking state between them.
"""

from __future__ import annotations

import json

from fastapi import FastAPI
from starlette.types import ASGIApp, Receive, Scope, Send

from .errors import ERROR_PAYLOAD_TOO_LARGE, register_error_handlers
from .routes import router as todos_router
from .settings import Settings, load_settings
from .store import TodoStore

API_TITLE = "ToDo Service"
API_VERSION = "1.0.0"
API_DESCRIPTION = (
    "A versioned REST API for managing ToDo items. Read endpoints are safe and "
    "unauthenticated; create and delete require a Bearer token."
)


class BodySizeLimitMiddleware:
    """Reject requests whose body exceeds the configured maximum size.

    A pure-ASGI middleware. Enforcement happens before the request reaches the
    application: both the advertised ``Content-Length`` and the actual streamed
    byte count are checked, so a lying or absent header cannot smuggle an
    oversized payload through. Bodies within the limit are buffered and replayed
    downstream unchanged.
    """

    def __init__(self, app: ASGIApp, max_body_bytes: int) -> None:
        self.app = app
        self._max = max_body_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers") or [])
        declared = headers.get(b"content-length")
        if declared is not None:
            try:
                if int(declared) > self._max:
                    await self._reject(send)
                    return
            except ValueError:
                await self._reject(send)
                return

        body = b""
        disconnected = False
        while True:
            message = await receive()
            if message["type"] == "http.request":
                body += message.get("body", b"")
                if len(body) > self._max:
                    await self._reject(send)
                    return
                if not message.get("more_body", False):
                    break
            else:  # e.g. http.disconnect
                disconnected = True
                break

        replayed = False

        async def replay() -> dict:
            nonlocal replayed
            if disconnected or replayed:
                return {"type": "http.disconnect"}
            replayed = True
            return {"type": "http.request", "body": body, "more_body": False}

        await self.app(scope, replay, send)

    async def _reject(self, send: Send) -> None:
        payload = json.dumps(
            {
                "error": ERROR_PAYLOAD_TOO_LARGE,
                "message": (
                    f"Request body exceeds the maximum allowed size of "
                    f"{self._max} bytes."
                ),
            }
        ).encode()
        await send(
            {
                "type": "http.response.start",
                "status": 413,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(payload)).encode()),
                ],
            }
        )
        await send({"type": "http.response.body", "body": payload})


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build and return a configured FastAPI application."""
    settings = settings or load_settings()

    app = FastAPI(
        title=API_TITLE,
        version=API_VERSION,
        description=API_DESCRIPTION,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    app.state.settings = settings
    app.state.store = TodoStore()

    app.add_middleware(BodySizeLimitMiddleware, max_body_bytes=settings.max_body_bytes)

    register_error_handlers(app)

    @app.get("/health", tags=["meta"], summary="Liveness check (unauthenticated)")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(todos_router)

    return app


__all__ = ["create_app", "BodySizeLimitMiddleware"]
