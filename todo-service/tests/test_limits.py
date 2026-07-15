"""The shared limits module is the single source of truth for every layer."""

from __future__ import annotations

from todo_service import limits, models
from todo_service.settings import Settings
from tests.conftest import TEST_TOKEN


def test_models_reexport_the_shared_limits():
    assert models.TITLE_MAX_LENGTH is limits.TITLE_MAX_LENGTH
    assert models.DESCRIPTION_MAX_LENGTH is limits.DESCRIPTION_MAX_LENGTH
    assert models.TAG_MAX_LENGTH is limits.TAG_MAX_LENGTH
    assert models.MAX_TAGS is limits.MAX_TAGS


def test_settings_defaults_track_the_shared_limits():
    s = Settings()
    assert s.default_page_size == limits.DEFAULT_PAGE_SIZE
    assert s.max_page_size == limits.MAX_PAGE_SIZE
    assert s.max_body_bytes == limits.MAX_BODY_BYTES


def test_routes_use_the_shared_limits(client):
    """The list endpoint's default page size equals the shared default."""
    headers = {"Authorization": f"Bearer {TEST_TOKEN}"}
    for i in range(limits.DEFAULT_PAGE_SIZE + 5):
        client.post("/v1/todos", json={"title": f"t{i}"}, headers=headers)
    page = client.get("/v1/todos").json()
    assert page["limit"] == limits.DEFAULT_PAGE_SIZE
    assert len(page["items"]) == limits.DEFAULT_PAGE_SIZE


def test_list_endpoint_enforces_maximum_page_size(client):
    resp = client.get("/v1/todos", params={"limit": limits.MAX_PAGE_SIZE + 1})
    assert resp.status_code == 400


def test_max_page_size_is_accepted(client):
    resp = client.get("/v1/todos", params={"limit": limits.MAX_PAGE_SIZE})
    assert resp.status_code == 200
    assert resp.json()["limit"] == limits.MAX_PAGE_SIZE


def test_search_endpoint_enforces_maximum_page_size(client):
    """The search route shares the same clamp helper and must reject over-max."""
    resp = client.get("/v1/todos/search", params={"limit": limits.MAX_PAGE_SIZE + 1})
    assert resp.status_code == 400


def test_search_max_page_size_is_accepted(client):
    resp = client.get("/v1/todos/search", params={"limit": limits.MAX_PAGE_SIZE})
    assert resp.status_code == 200
    assert resp.json()["limit"] == limits.MAX_PAGE_SIZE
