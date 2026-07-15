"""ASGI entrypoint for running the service under uvicorn.

Run with::

    uvicorn todo_service.main:app --reload

The application is constructed from the current environment (see
:mod:`todo_service.settings`).
"""

from __future__ import annotations

from .app import create_app

app = create_app()

__all__ = ["app"]
