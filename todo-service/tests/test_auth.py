"""Authentication / authorization for state-changing operations."""

from __future__ import annotations

from fastapi.testclient import TestClient

from todo_service.app import create_app
from todo_service.settings import Settings
from tests.conftest import TEST_TOKEN


def test_create_without_credentials_is_401(client):
    resp = client.post("/v1/todos", json={"title": "x"})
    assert resp.status_code == 401


def test_delete_without_credentials_is_401(client, auth_headers):
    created = client.post("/v1/todos", json={"title": "x"}, headers=auth_headers).json()
    resp = client.delete(f"/v1/todos/{created['id']}")
    assert resp.status_code == 401


def test_401_includes_www_authenticate_header(client):
    resp = client.post("/v1/todos", json={"title": "x"})
    assert resp.status_code == 401
    assert resp.headers.get("WWW-Authenticate") == "Bearer"


def test_create_with_wrong_token_is_401(client):
    resp = client.post(
        "/v1/todos",
        json={"title": "x"},
        headers={"Authorization": "Bearer not-the-token"},
    )
    assert resp.status_code == 401


def test_malformed_authorization_header_rejected(client):
    for bad in ["Bearer", "Basic abc", TEST_TOKEN, "Bearer  ", "Token xyz"]:
        resp = client.post(
            "/v1/todos", json={"title": "x"}, headers={"Authorization": bad}
        )
        assert resp.status_code == 401, bad


def test_unauthenticated_create_performs_no_state_change(client, auth_headers):
    client.post("/v1/todos", json={"title": "sneaky"})  # no auth -> rejected
    items = client.get("/v1/todos").json()["items"]
    assert all(t["title"] != "sneaky" for t in items)


def test_unauthenticated_delete_performs_no_state_change(client, auth_headers):
    created = client.post("/v1/todos", json={"title": "keep"}, headers=auth_headers).json()
    client.delete(f"/v1/todos/{created['id']}")  # no auth -> rejected
    assert client.get(f"/v1/todos/{created['id']}").status_code == 200


def test_no_tokens_configured_rejects_all_writes():
    """Fail-closed: with no tokens configured, every write is rejected."""
    app = create_app(settings=Settings(tokens=frozenset()))
    with TestClient(app) as c:
        assert c.post("/v1/todos", json={"title": "x"}).status_code == 401
        assert (
            c.post(
                "/v1/todos",
                json={"title": "x"},
                headers={"Authorization": f"Bearer {TEST_TOKEN}"},
            ).status_code
            == 401
        )


def test_token_never_leaked_in_error_body(client):
    secret = "super-secret-token-value"
    resp = client.post(
        "/v1/todos",
        json={"title": "x"},
        headers={"Authorization": f"Bearer {secret}"},
    )
    assert resp.status_code == 401
    assert secret not in resp.text
