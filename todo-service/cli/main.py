"""Click-based CLI that drives the ToDo Service over HTTP.

Environment configuration (with local defaults):

* ``TODO_API_URL``   – base URL of the service (default ``http://127.0.0.1:8000``)
* ``TODO_API_TOKEN`` – bearer token for write operations (never hard-coded)

The CLI is a thin HTTP client: authorization is enforced entirely server-side, so
running a write command without a token simply results in the server returning
``401``.
"""

from __future__ import annotations

import json
import sys

import click
import httpx

DEFAULT_BASE_URL = "http://127.0.0.1:8000"
ENV_BASE_URL = "TODO_API_URL"
ENV_TOKEN = "TODO_API_TOKEN"

# Per-request HTTP timeout (seconds) for the client's calls to the service.
REQUEST_TIMEOUT_S = 10.0

# Test hook: when set to an httpx transport (e.g. ASGITransport), the CLI routes
# requests through it instead of the network. Never used in production paths.
_TRANSPORT_OVERRIDE: httpx.BaseTransport | None = None


def _make_client(base_url: str, token: str | None) -> httpx.Client:
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return httpx.Client(
        base_url=base_url,
        headers=headers,
        timeout=REQUEST_TIMEOUT_S,
        transport=_TRANSPORT_OVERRIDE,
    )


def _fail(message: str, code: int = 1) -> None:
    click.echo(message, err=True)
    sys.exit(code)


def _handle_response(resp: httpx.Response) -> dict | list | None:
    if resp.status_code == 204:
        return None
    try:
        body = resp.json()
    except ValueError:
        body = None
    if resp.status_code >= 400:
        message = "request failed"
        if isinstance(body, dict):
            message = body.get("message") or body.get("error") or message
        _fail(f"Error {resp.status_code}: {message}")
    return body


@click.group(help="Command-line client for the ToDo Service.")
@click.option(
    "--base-url",
    envvar=ENV_BASE_URL,
    default=DEFAULT_BASE_URL,
    show_default=True,
    help=f"Service base URL (env: {ENV_BASE_URL}).",
)
@click.option(
    "--token",
    envvar=ENV_TOKEN,
    default=None,
    help=f"Bearer token for write operations (env: {ENV_TOKEN}).",
)
@click.pass_context
def cli(ctx: click.Context, base_url: str, token: str | None) -> None:
    ctx.ensure_object(dict)
    ctx.obj["base_url"] = base_url
    ctx.obj["token"] = token


@cli.command("add", help="Create a ToDo (requires a token).")
@click.argument("title")
@click.option("--description", default=None, help="Optional description.")
@click.option("--tag", "tags", multiple=True, help="Tag (repeatable).")
@click.option("--completed", is_flag=True, default=False, help="Mark as completed.")
@click.pass_context
def add(
    ctx: click.Context,
    title: str,
    description: str | None,
    tags: tuple[str, ...],
    completed: bool,
) -> None:
    payload: dict = {"title": title, "completed": completed}
    if description is not None:
        payload["description"] = description
    if tags:
        payload["tags"] = list(tags)
    with _make_client(ctx.obj["base_url"], ctx.obj["token"]) as client:
        resp = client.post("/v1/todos", json=payload)
    todo = _handle_response(resp)
    click.echo(json.dumps(todo, indent=2))


@cli.command("list", help="List ToDos (most-recent first).")
@click.option("--limit", type=int, default=None, help="Page size.")
@click.option("--offset", type=int, default=0, help="Page offset.")
@click.pass_context
def list_(ctx: click.Context, limit: int | None, offset: int) -> None:
    params: dict = {"offset": offset}
    if limit is not None:
        params["limit"] = limit
    with _make_client(ctx.obj["base_url"], ctx.obj["token"]) as client:
        resp = client.get("/v1/todos", params=params)
    body = _handle_response(resp)
    click.echo(json.dumps(body, indent=2))


@cli.command("search", help="Search ToDos by text and/or completion status.")
@click.option("--query", "-q", default=None, help="Free-text query.")
@click.option(
    "--completed",
    type=click.Choice(["true", "false"]),
    default=None,
    help="Filter by completion status.",
)
@click.option("--limit", type=int, default=None, help="Page size.")
@click.option("--offset", type=int, default=0, help="Page offset.")
@click.pass_context
def search(
    ctx: click.Context,
    query: str | None,
    completed: str | None,
    limit: int | None,
    offset: int,
) -> None:
    params: dict = {"offset": offset}
    if query is not None:
        params["q"] = query
    if completed is not None:
        params["completed"] = completed
    if limit is not None:
        params["limit"] = limit
    with _make_client(ctx.obj["base_url"], ctx.obj["token"]) as client:
        resp = client.get("/v1/todos/search", params=params)
    body = _handle_response(resp)
    click.echo(json.dumps(body, indent=2))


@cli.command("get", help="Fetch a single ToDo by id.")
@click.argument("todo_id")
@click.pass_context
def get(ctx: click.Context, todo_id: str) -> None:
    with _make_client(ctx.obj["base_url"], ctx.obj["token"]) as client:
        resp = client.get(f"/v1/todos/{todo_id}")
    todo = _handle_response(resp)
    click.echo(json.dumps(todo, indent=2))


@cli.command("delete", help="Delete a ToDo by id (requires a token).")
@click.argument("todo_id")
@click.pass_context
def delete(ctx: click.Context, todo_id: str) -> None:
    with _make_client(ctx.obj["base_url"], ctx.obj["token"]) as client:
        resp = client.delete(f"/v1/todos/{todo_id}")
    _handle_response(resp)
    click.echo(f"Deleted {todo_id}")


def main() -> None:  # pragma: no cover - console-script entry
    cli()


if __name__ == "__main__":  # pragma: no cover
    main()
