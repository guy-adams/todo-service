"""CLI tests: the click client drives the API over HTTP (via an ASGI transport)."""

from __future__ import annotations

import json

import pytest
from click.testing import CliRunner
from starlette.testclient import TestClient

import cli.main as cli_main
from cli.main import cli
from tests.conftest import TEST_TOKEN


@pytest.fixture()
def runner(app):
    """A CliRunner whose CLI is wired to the in-process app.

    The CLI issues real HTTP requests through httpx; here we point its transport
    at Starlette's in-process test transport (a sync transport that runs the ASGI
    app) so the command path is exercised end-to-end without opening a socket.
    """
    test_client = TestClient(app)
    cli_main._TRANSPORT_OVERRIDE = test_client._transport
    try:
        yield CliRunner()
    finally:
        cli_main._TRANSPORT_OVERRIDE = None


def _invoke(runner, *args, token=TEST_TOKEN):
    base = ["--base-url", "http://testserver"]
    if token is not None:
        base += ["--token", token]
    return runner.invoke(cli, base + list(args), catch_exceptions=False)


def test_cli_add_then_list(runner):
    add = _invoke(runner, "add", "Buy milk")
    assert add.exit_code == 0
    created = json.loads(add.output)
    assert created["title"] == "Buy milk"

    listed = _invoke(runner, "list")
    assert listed.exit_code == 0
    body = json.loads(listed.output)
    assert any(t["id"] == created["id"] for t in body["items"])


def test_cli_add_with_tags_and_search(runner):
    _invoke(runner, "add", "Read book", "--tag", "leisure", "--tag", "weekend")
    result = _invoke(runner, "search", "-q", "leisure")
    assert result.exit_code == 0
    items = json.loads(result.output)["items"]
    assert len(items) == 1
    assert items[0]["title"] == "Read book"


def test_cli_get_and_delete(runner):
    add = _invoke(runner, "add", "Temp")
    todo_id = json.loads(add.output)["id"]

    got = _invoke(runner, "get", todo_id)
    assert got.exit_code == 0
    assert json.loads(got.output)["id"] == todo_id

    deleted = _invoke(runner, "delete", todo_id)
    assert deleted.exit_code == 0
    assert todo_id in deleted.output

    missing = _invoke(runner, "get", todo_id)
    assert missing.exit_code != 0  # 404 surfaces as a non-zero exit


def _all_output(result) -> str:
    text = result.output or ""
    try:
        if result.stderr_bytes is not None:
            text += result.stderr
    except (ValueError, AttributeError):
        pass
    return text


def test_cli_add_without_token_fails(runner):
    result = _invoke(runner, "add", "No auth", token=None)
    # Server rejects the unauthenticated write; the CLI exits non-zero.
    assert result.exit_code != 0
    combined = _all_output(result).lower()
    assert "401" in combined or "credentials" in combined


def test_cli_search_filter_by_completed(runner):
    _invoke(runner, "add", "done task", "--completed")
    _invoke(runner, "add", "open task")
    result = _invoke(runner, "search", "--completed", "true")
    items = json.loads(result.output)["items"]
    assert len(items) == 1
    assert items[0]["completed"] is True
