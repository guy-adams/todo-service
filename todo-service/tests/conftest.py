"""Shared pytest fixtures.

Every test gets a freshly constructed application (and therefore a fresh, isolated
in-memory store) with a known set of API tokens, plus a matching ``TestClient``.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from todo_service.app import create_app
from todo_service.settings import Settings

# A test-only token. Real deployments source tokens from the environment; this
# value exists only inside the test process and is never a production secret.
TEST_TOKEN = "test-token-abc123"


@pytest.fixture()
def settings() -> Settings:
    return Settings(tokens=frozenset({TEST_TOKEN}))


@pytest.fixture()
def app(settings):
    return create_app(settings=settings)


@pytest.fixture()
def client(app):
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def auth_headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {TEST_TOKEN}"}
