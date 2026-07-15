"""Input validation, size limits, injection-safety, and mass-assignment defence."""

from __future__ import annotations

from todo_service import limits
from tests.conftest import TEST_TOKEN


AUTH = {"Authorization": f"Bearer {TEST_TOKEN}"}


def test_missing_title_is_400(client):
    resp = client.post("/v1/todos", json={"description": "no title"}, headers=AUTH)
    assert resp.status_code == 400
    assert resp.json()["error"]


def test_empty_title_is_400(client):
    resp = client.post("/v1/todos", json={"title": ""}, headers=AUTH)
    assert resp.status_code == 400


def test_whitespace_only_title_is_400_and_not_persisted(client):
    resp = client.post("/v1/todos", json={"title": "   "}, headers=AUTH)
    assert resp.status_code == 400
    assert client.get("/v1/todos").json()["total"] == 0


def test_wrong_type_title_is_400(client):
    resp = client.post("/v1/todos", json={"title": 123}, headers=AUTH)
    assert resp.status_code == 400


def test_wrong_type_completed_is_400(client):
    resp = client.post(
        "/v1/todos", json={"title": "x", "completed": "yes please"}, headers=AUTH
    )
    assert resp.status_code == 400


def test_malformed_json_is_400(client):
    resp = client.post(
        "/v1/todos",
        content="{not valid json",
        headers={**AUTH, "Content-Type": "application/json"},
    )
    assert resp.status_code == 400


def test_unknown_field_is_rejected(client):
    resp = client.post(
        "/v1/todos", json={"title": "x", "surprise": "value"}, headers=AUTH
    )
    assert resp.status_code == 400


def test_client_supplied_id_and_created_at_not_trusted(client):
    resp = client.post(
        "/v1/todos",
        json={"title": "x", "id": "attacker", "created_at": "1999-01-01T00:00:00Z"},
        headers=AUTH,
    )
    # extra="forbid" => supplying server-generated fields is rejected outright.
    assert resp.status_code == 400
    # And nothing with the forged id exists.
    assert client.get("/v1/todos/attacker").status_code == 404


def test_title_at_max_length_accepted(client):
    resp = client.post(
        "/v1/todos", json={"title": "a" * limits.TITLE_MAX_LENGTH}, headers=AUTH
    )
    assert resp.status_code == 201


def test_title_over_max_length_is_400_and_not_persisted(client):
    resp = client.post(
        "/v1/todos", json={"title": "a" * (limits.TITLE_MAX_LENGTH + 1)}, headers=AUTH
    )
    assert resp.status_code == 400
    assert client.get("/v1/todos").json()["total"] == 0


def test_oversized_description_is_400(client):
    resp = client.post(
        "/v1/todos",
        json={"title": "x", "description": "d" * (limits.DESCRIPTION_MAX_LENGTH + 1)},
        headers=AUTH,
    )
    assert resp.status_code == 400


def test_oversized_tag_is_400(client):
    resp = client.post(
        "/v1/todos",
        json={"title": "x", "tags": ["t" * (limits.TAG_MAX_LENGTH + 1)]},
        headers=AUTH,
    )
    assert resp.status_code == 400


def test_too_many_tags_is_400(client):
    resp = client.post(
        "/v1/todos",
        json={"title": "x", "tags": [f"t{i}" for i in range(limits.MAX_TAGS + 1)]},
        headers=AUTH,
    )
    assert resp.status_code == 400


def test_oversized_body_is_rejected(client):
    huge = "a" * (limits.MAX_BODY_BYTES + 1024)
    resp = client.post("/v1/todos", json={"title": "x", "description": huge}, headers=AUTH)
    assert resp.status_code == 413
    assert resp.json()["error"]


def test_oversized_search_query_is_400(client):
    resp = client.get(
        "/v1/todos/search", params={"q": "a" * (limits.SEARCH_QUERY_MAX_LENGTH + 1)}
    )
    assert resp.status_code == 400


def test_invalid_limit_is_400(client):
    assert client.get("/v1/todos", params={"limit": 0}).status_code == 400
    assert client.get("/v1/todos", params={"limit": "abc"}).status_code == 400


def test_negative_offset_is_400(client):
    assert client.get("/v1/todos", params={"offset": -5}).status_code == 400


def test_injection_style_search_is_safe(client):
    """A query containing SQL/markup metacharacters is treated as literal text."""
    client.post("/v1/todos", json={"title": "normal item"}, headers=AUTH)
    payloads = ["'; DROP TABLE todos;--", "<script>alert(1)</script>", "%25%27 OR 1=1"]
    for q in payloads:
        resp = client.get("/v1/todos/search", params={"q": q})
        assert resp.status_code == 200
        # Nothing matches, and the service stays healthy / data intact.
        assert resp.json()["items"] == []
    assert client.get("/v1/todos").json()["total"] == 1
