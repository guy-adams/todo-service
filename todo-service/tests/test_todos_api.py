"""Happy-path behaviour of the /v1/todos endpoints."""

from __future__ import annotations

from tests.conftest import TEST_TOKEN


def _create(client, auth_headers, **fields):
    body = {"title": "task"}
    body.update(fields)
    return client.post("/v1/todos", json=body, headers=auth_headers)


def test_create_with_title_only_returns_201(client, auth_headers):
    resp = client.post("/v1/todos", json={"title": "Buy milk"}, headers=auth_headers)
    assert resp.status_code == 201
    body = resp.json()
    assert body["title"] == "Buy milk"
    assert body["completed"] is False
    assert body["id"]
    assert body["created_at"]


def test_server_assigns_identity_and_timestamp(client, auth_headers):
    resp = client.post("/v1/todos", json={"title": "no id supplied"}, headers=auth_headers)
    body = resp.json()
    assert isinstance(body["id"], str) and body["id"]
    assert body["created_at"]


def test_create_with_all_fields(client, auth_headers):
    resp = _create(
        client,
        auth_headers,
        title="Full",
        description="a description",
        completed=True,
        tags=["home", "urgent"],
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["description"] == "a description"
    assert body["completed"] is True
    assert body["tags"] == ["home", "urgent"]


def test_get_existing_returns_200(client, auth_headers):
    created = _create(client, auth_headers, title="fetch me").json()
    resp = client.get(f"/v1/todos/{created['id']}")
    assert resp.status_code == 200
    assert resp.json()["id"] == created["id"]


def test_get_missing_returns_404(client):
    resp = client.get("/v1/todos/does-not-exist")
    assert resp.status_code == 404
    assert resp.json()["error"]


def test_delete_returns_204_and_removes(client, auth_headers):
    created = _create(client, auth_headers, title="delete me").json()
    resp = client.delete(f"/v1/todos/{created['id']}", headers=auth_headers)
    assert resp.status_code == 204
    assert resp.content == b""
    assert client.get(f"/v1/todos/{created['id']}").status_code == 404


def test_delete_missing_returns_404(client, auth_headers):
    resp = client.delete("/v1/todos/missing", headers=auth_headers)
    assert resp.status_code == 404


def test_delete_then_absent_from_listing(client, auth_headers):
    a = _create(client, auth_headers, title="keep").json()
    b = _create(client, auth_headers, title="remove").json()
    client.delete(f"/v1/todos/{b['id']}", headers=auth_headers)
    ids = [t["id"] for t in client.get("/v1/todos").json()["items"]]
    assert a["id"] in ids
    assert b["id"] not in ids


def test_default_listing_most_recent_first(client, auth_headers):
    first = _create(client, auth_headers, title="first").json()
    second = _create(client, auth_headers, title="second").json()
    items = client.get("/v1/todos").json()["items"]
    assert items[0]["id"] == second["id"]
    assert items[1]["id"] == first["id"]


def test_pagination_limit_and_offset(client, auth_headers):
    created = [_create(client, auth_headers, title=f"t{i}").json() for i in range(5)]
    page = client.get("/v1/todos", params={"limit": 2, "offset": 0}).json()
    assert page["limit"] == 2
    assert page["offset"] == 0
    assert page["total"] == 5
    assert len(page["items"]) == 2
    # Most-recent first => newest created is t4.
    assert page["items"][0]["id"] == created[-1]["id"]
    page2 = client.get("/v1/todos", params={"limit": 2, "offset": 2}).json()
    assert len(page2["items"]) == 2
    assert page2["items"][0]["id"] != page["items"][0]["id"]


def test_limit_over_maximum_is_rejected(client):
    resp = client.get("/v1/todos", params={"limit": 10_000})
    assert resp.status_code == 400
    assert resp.json()["error"]


def test_negative_offset_rejected(client):
    resp = client.get("/v1/todos", params={"offset": -1})
    assert resp.status_code == 400


def test_search_text_query_case_insensitive(client, auth_headers):
    _create(client, auth_headers, title="Buy MILK")
    _create(client, auth_headers, title="call bank")
    items = client.get("/v1/todos/search", params={"q": "milk"}).json()["items"]
    assert len(items) == 1
    assert items[0]["title"] == "Buy MILK"


def test_search_matches_description_and_tags(client, auth_headers):
    _create(client, auth_headers, title="A", description="contains needle here")
    _create(client, auth_headers, title="B", tags=["needle"])
    _create(client, auth_headers, title="C")
    items = client.get("/v1/todos/search", params={"q": "needle"}).json()["items"]
    assert {t["title"] for t in items} == {"A", "B"}


def test_search_filter_by_completed(client, auth_headers):
    _create(client, auth_headers, title="done", completed=True)
    _create(client, auth_headers, title="todo", completed=False)
    items = client.get("/v1/todos/search", params={"completed": "true"}).json()["items"]
    assert len(items) == 1
    assert items[0]["completed"] is True


def test_search_combined_query_and_status(client, auth_headers):
    _create(client, auth_headers, title="milk done", completed=True)
    _create(client, auth_headers, title="milk todo", completed=False)
    items = client.get(
        "/v1/todos/search", params={"q": "milk", "completed": "false"}
    ).json()["items"]
    assert len(items) == 1
    assert items[0]["title"] == "milk todo"


def test_search_isolated_across_app_instances(settings, auth_headers):
    """A second app instance must not see the first instance's data."""
    from fastapi.testclient import TestClient

    from todo_service.app import create_app
    from todo_service.settings import Settings

    app1 = create_app(settings=settings)
    app2 = create_app(settings=Settings(tokens=settings.tokens))
    with TestClient(app1) as c1, TestClient(app2) as c2:
        c1.post("/v1/todos", json={"title": "only in app1"}, headers=auth_headers)
        assert c2.get("/v1/todos/search", params={"q": "app1"}).json()["items"] == []


def test_health_is_unauthenticated(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_reads_do_not_require_auth(client, auth_headers):
    # Seed with auth, then read without it.
    _create(client, auth_headers, title="visible")
    assert client.get("/v1/todos").status_code == 200
    assert client.get("/v1/todos/search").status_code == 200
