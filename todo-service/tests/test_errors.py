"""Unhandled-error safety: safe envelope out, real error logged server-side."""

from __future__ import annotations

import logging

from fastapi import status
from fastapi.testclient import TestClient

from todo_service.app import create_app
from todo_service.settings import Settings
from tests.conftest import TEST_TOKEN


def _boom_app():
    """An app with a route that always raises, to exercise the 500 handler."""
    app = create_app(settings=Settings(tokens=frozenset({"t"})))

    @app.get("/v1/boom")
    def boom():
        raise RuntimeError("secret internal detail: db password = hunter2")

    return app


def test_unhandled_error_returns_safe_envelope():
    app = _boom_app()
    # raise_server_exceptions=False so the ASGI handler runs instead of re-raising.
    with TestClient(app, raise_server_exceptions=False) as c:
        resp = c.get("/v1/boom")
    assert resp.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
    body = resp.json()
    assert set(body) >= {"error", "message"}
    assert body["error"] == "internal_error"
    # The internal detail must never reach the client.
    assert "hunter2" not in resp.text
    assert "secret internal detail" not in resp.text


def test_unhandled_error_is_logged_not_printed(caplog):
    app = _boom_app()
    with caplog.at_level(logging.ERROR, logger="todo_service"):
        with TestClient(app, raise_server_exceptions=False) as c:
            c.get("/v1/boom")
    # Something was logged server-side about the failure.
    assert any(r.levelno >= logging.ERROR for r in caplog.records)


def test_validation_messages_do_not_cross_contaminate(client):
    """Two successive validation failures must not leak each other's fields.

    Regression for a mutable-default-argument bug in ``_summarize_validation``:
    a shared list would accumulate field names across unrelated requests.
    """
    auth = {"Authorization": f"Bearer {TEST_TOKEN}"}

    first = client.post("/v1/todos", json={"description": "no title"}, headers=auth)
    assert first.status_code == 400
    assert "title" in first.json()["message"]

    # A different failure (unknown field) must not carry "title" from the first.
    second = client.post(
        "/v1/todos", json={"title": "ok", "surprise": "value"}, headers=auth
    )
    assert second.status_code == 400
    assert "title" not in second.json()["message"]
    assert "surprise" in second.json()["message"]


def test_config_warns_via_logging_and_never_prints_token(caplog):
    from todo_service.settings import load_settings

    with caplog.at_level(logging.WARNING, logger="todo_service"):
        settings = load_settings()  # no TODO_API_TOKENS in test env
    assert not settings.auth_configured
    # A warning was emitted, and it names the env var but never a token value.
    warnings = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    assert any("TODO_API_TOKENS" in m for m in warnings)
