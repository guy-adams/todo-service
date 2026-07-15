"""Backwards-compatibility / contract tests.

These assert the *shape* of every public response and the *status code* of every
public endpoint, so that accidental changes to the wire contract are caught. If
one of these fails, a client integration would break.
"""

from __future__ import annotations

from tests.conftest import TEST_TOKEN

AUTH = {"Authorization": f"Bearer {TEST_TOKEN}"}

# The stable status-code map that clients depend on.
EXPECTED_STATUS = {
    "create": 201,
    "list": 200,
    "search": 200,
    "get": 200,
    "get_missing": 404,
    "delete": 204,
    "delete_missing": 404,
    "unauthenticated_write": 401,
    "invalid_body": 400,
}

TODO_FIELDS = {"id", "title", "description", "completed", "tags", "created_at"}
LIST_FIELDS = {"items", "total", "limit", "offset"}
ERROR_FIELDS = {"error", "message"}


def _create(client):
    return client.post("/v1/todos", json={"title": "contract"}, headers=AUTH)


def test_create_response_shape_and_status(client):
    resp = _create(client)
    assert resp.status_code == EXPECTED_STATUS["create"]
    assert resp.headers["content-type"].startswith("application/json")
    body = resp.json()
    assert TODO_FIELDS <= set(body)
    assert isinstance(body["id"], str)
    assert isinstance(body["completed"], bool)
    assert isinstance(body["tags"], list)


def test_list_response_shape_and_status(client):
    _create(client)
    resp = client.get("/v1/todos")
    assert resp.status_code == EXPECTED_STATUS["list"]
    body = resp.json()
    assert LIST_FIELDS <= set(body)
    assert isinstance(body["items"], list)
    assert isinstance(body["total"], int)
    assert isinstance(body["limit"], int)
    assert isinstance(body["offset"], int)
    assert TODO_FIELDS <= set(body["items"][0])


def test_search_response_shape_and_status(client):
    _create(client)
    resp = client.get("/v1/todos/search", params={"q": "contract"})
    assert resp.status_code == EXPECTED_STATUS["search"]
    body = resp.json()
    assert LIST_FIELDS <= set(body)


def test_get_response_shape_and_status(client):
    created = _create(client).json()
    resp = client.get(f"/v1/todos/{created['id']}")
    assert resp.status_code == EXPECTED_STATUS["get"]
    assert TODO_FIELDS <= set(resp.json())


def test_delete_returns_204_no_body(client):
    created = _create(client).json()
    resp = client.delete(f"/v1/todos/{created['id']}", headers=AUTH)
    assert resp.status_code == EXPECTED_STATUS["delete"]
    assert resp.content == b""


def test_status_code_map_is_stable(client):
    created = _create(client).json()
    assert _create(client).status_code == EXPECTED_STATUS["create"]
    assert client.get("/v1/todos").status_code == EXPECTED_STATUS["list"]
    assert client.get("/v1/todos/search").status_code == EXPECTED_STATUS["search"]
    assert client.get(f"/v1/todos/{created['id']}").status_code == EXPECTED_STATUS["get"]
    assert client.get("/v1/todos/nope").status_code == EXPECTED_STATUS["get_missing"]
    assert client.delete("/v1/todos/nope", headers=AUTH).status_code == EXPECTED_STATUS["delete_missing"]
    assert client.post("/v1/todos", json={"title": "x"}).status_code == EXPECTED_STATUS["unauthenticated_write"]
    assert client.post("/v1/todos", json={}, headers=AUTH).status_code == EXPECTED_STATUS["invalid_body"]


def test_create_uses_post_and_returns_201(client):
    # GET on the collection must not create anything (safe/idempotent read).
    before = client.get("/v1/todos").json()["total"]
    client.get("/v1/todos")
    after = client.get("/v1/todos").json()["total"]
    assert before == after
    assert _create(client).status_code == 201


def test_error_envelope_shape_on_400(client):
    body = client.post("/v1/todos", json={}, headers=AUTH).json()
    assert ERROR_FIELDS <= set(body)
    assert isinstance(body["error"], str)
    assert isinstance(body["message"], str)


def test_error_envelope_shape_on_401(client):
    body = client.post("/v1/todos", json={"title": "x"}).json()
    assert ERROR_FIELDS <= set(body)


def test_error_envelope_shape_on_404(client):
    resp = client.get("/v1/todos/missing")
    assert resp.status_code == 404
    body = resp.json()
    assert ERROR_FIELDS <= set(body)
    assert resp.headers["content-type"].startswith("application/json")


def test_errors_do_not_leak_internal_details(client):
    body = client.get("/v1/todos/missing").json()
    text = (body.get("message", "") + body.get("error", "")).lower()
    for leak in ["traceback", "file \"", "line ", "sqlalchemy", "exception:"]:
        assert leak not in text


def test_openapi_document_is_valid_and_lists_endpoints(client):
    resp = client.get("/openapi.json")
    assert resp.status_code == 200
    doc = resp.json()
    assert doc["openapi"].startswith("3.")
    paths = doc["paths"]
    assert "/v1/todos" in paths
    assert "/v1/todos/{todo_id}" in paths
    assert "/v1/todos/search" in paths
    assert "post" in paths["/v1/todos"]
    assert "get" in paths["/v1/todos"]
    assert "delete" in paths["/v1/todos/{todo_id}"]


def test_docs_endpoint_is_served(client):
    resp = client.get("/docs")
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]
