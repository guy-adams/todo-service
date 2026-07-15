"""Companion command-line client for the ToDo Service.

The CLI talks to the service strictly over HTTP; it enforces nothing itself and
holds no authority — the server is the sole arbiter of authorization. Configuration
(base URL and bearer token) is read from the environment, never hard-coded.
"""

from .main import cli

__all__ = ["cli"]
