"""ToDo microservice package.

A small, versioned REST API for managing ToDo items, implemented with FastAPI.
The public entry point is :func:`todo_service.app.create_app`.
"""

from .app import create_app

__all__ = ["create_app"]
__version__ = "1.0.0"
