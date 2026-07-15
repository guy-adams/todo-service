"""The versioned ``/v1/todos`` resource routes.

Reads (list, search, get) are safe, idempotent, and unauthenticated. Writes
(create, delete) depend on :func:`todo_service.auth.require_auth`. Pagination
parameters share their bounds with :mod:`todo_service.limits` via the shared
settings object.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request, Response, status

from . import limits
from .auth import require_auth
from .errors import APIError, ERROR_NOT_FOUND, ERROR_VALIDATION
from .models import Todo, TodoCreate, TodoList
from .store import TodoStore

router = APIRouter(prefix="/v1/todos", tags=["todos"])


def _store(request: Request) -> TodoStore:
    return request.app.state.store


def _not_found(todo_id: str) -> APIError:
    return APIError(
        status_code=status.HTTP_404_NOT_FOUND,
        code=ERROR_NOT_FOUND,
        message=f"ToDo '{todo_id}' was not found.",
    )


@router.post(
    "",
    response_model=Todo,
    status_code=status.HTTP_201_CREATED,
    summary="Create a ToDo",
    dependencies=[Depends(require_auth)],
)
def create_todo(payload: TodoCreate, request: Request) -> Todo:
    """Create a ToDo. Requires authentication; returns 201 with the new item."""
    return _store(request).create(payload)


@router.get(
    "",
    response_model=TodoList,
    summary="List ToDos (paginated, most-recent first)",
)
def list_todos(
    request: Request,
    limit: Annotated[int | None, Query(ge=1)] = None,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> TodoList:
    """List items, newest first, paginated with ``limit`` and ``offset``."""
    settings = request.app.state.settings
    effective_limit = _clamp_limit(limit, settings.default_page_size, settings.max_page_size)
    items, total = _store(request).list(effective_limit, offset)
    return TodoList(items=items, total=total, limit=effective_limit, offset=offset)


@router.get(
    "/search",
    response_model=TodoList,
    summary="Search ToDos by text and/or completion status",
)
def search_todos(
    request: Request,
    q: Annotated[str | None, Query(max_length=limits.SEARCH_QUERY_MAX_LENGTH)] = None,
    completed: Annotated[bool | None, Query()] = None,
    limit: Annotated[int | None, Query(ge=1)] = None,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> TodoList:
    """Free-text search over title/description/tags with an optional status filter."""
    settings = request.app.state.settings
    effective_limit = _clamp_limit(limit, settings.default_page_size, settings.max_page_size)
    items, total = _store(request).search(q, completed, effective_limit, offset)
    return TodoList(items=items, total=total, limit=effective_limit, offset=offset)


@router.get(
    "/{todo_id}",
    response_model=Todo,
    summary="Get a single ToDo",
)
def get_todo(
    request: Request,
    todo_id: Annotated[str, Path(max_length=limits.TODO_ID_MAX_LENGTH)],
) -> Todo:
    """Return one item, or 404 if it does not exist."""
    todo = _store(request).get(todo_id)
    if todo is None:
        raise _not_found(todo_id)
    return todo


@router.delete(
    "/{todo_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a ToDo",
    dependencies=[Depends(require_auth)],
)
def delete_todo(
    request: Request,
    todo_id: Annotated[str, Path(max_length=limits.TODO_ID_MAX_LENGTH)],
) -> Response:
    """Delete an item. Requires authentication; 204 on success, 404 if absent."""
    if not _store(request).delete(todo_id):
        raise _not_found(todo_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _clamp_limit(limit: int | None, default: int, maximum: int) -> int:
    """Apply the default page size and enforce the maximum page size.

    ``limit`` has already been validated as ``>= 1`` by FastAPI. A caller asking
    for more than the configured maximum is rejected with 400 rather than being
    silently clamped, so the enforced bound is explicit and observable.
    """
    if limit is None:
        return min(default, maximum)
    if limit > maximum:
        raise APIError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code=ERROR_VALIDATION,
            message=f"limit must not exceed {maximum}.",
        )
    return limit


__all__ = ["router"]
