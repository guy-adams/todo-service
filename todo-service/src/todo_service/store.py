"""In-process ToDo store.

A simple thread-safe, in-memory store. It survives for the lifetime of the running
service and — because each application instance owns its own :class:`TodoStore` —
is naturally isolated per test. All matching is done in Python over stored values,
so no user input is ever interpolated into a query string (injection-safe by
construction). If this were backed by SQLite it would use parameterised queries
for the same guarantee.
"""

from __future__ import annotations

import logging
import threading
import uuid
from datetime import datetime, timezone
from itertools import count

from .models import Todo, TodoCreate

logger = logging.getLogger("todo_service")


class TodoStore:
    """Thread-safe in-memory collection of ToDo items."""

    def __init__(self) -> None:
        self._items: dict[str, Todo] = {}
        # Monotonic sequence guarantees a stable "most-recent first" order even
        # when two items share a created_at timestamp.
        self._seq = count()
        self._order: dict[str, int] = {}
        self._lock = threading.Lock()

    def create(self, payload: TodoCreate) -> Todo:
        """Persist a new item, assigning a server-generated id and timestamp."""
        todo = Todo(
            id=uuid.uuid4().hex,
            title=payload.title,
            description=payload.description,
            completed=payload.completed,
            tags=list(payload.tags or []),
            created_at=datetime.now(timezone.utc),
        )
        with self._lock:
            self._items[todo.id] = todo
            self._order[todo.id] = next(self._seq)
        return todo

    def get(self, todo_id: str) -> Todo | None:
        with self._lock:
            return self._items.get(todo_id)

    def delete(self, todo_id: str) -> bool:
        """Remove an item; return True if it existed."""
        with self._lock:
            existed = self._items.pop(todo_id, None) is not None
            self._order.pop(todo_id, None)
            return existed

    def _sorted(self) -> list[Todo]:
        """All items, most-recent (highest insertion sequence) first."""
        with self._lock:
            return sorted(
                self._items.values(),
                key=lambda t: self._order.get(t.id, 0),
                reverse=True,
            )

    def list(self, limit: int, offset: int) -> tuple[list[Todo], int]:
        """Return a page of items plus the total count of all items."""
        ordered = self._sorted()
        total = len(ordered)
        return ordered[offset : offset + limit], total

    def search(
        self,
        query: str | None,
        completed: bool | None,
        limit: int,
        offset: int,
    ) -> tuple[list[Todo], int]:
        """Filter by free-text query and/or completion status, then paginate.

        The query is matched case-insensitively against title, description, and
        tags as an ordinary Python substring test — it is treated purely as data
        and can never alter query structure.
        """
        ordered = self._sorted()

        if completed is not None:
            ordered = [t for t in ordered if t.completed == completed]

        if query:
            needle = query.casefold()
            ordered = [t for t in ordered if _matches(t, needle)]

        total = len(ordered)
        return ordered[offset : offset + limit], total


def _matches(todo: Todo, needle: str) -> bool:
    # ``title``/``description``/``tags`` are already validated as strings by
    # pydantic, so the guard below is pure defense-in-depth: a genuinely
    # unexpected value type is logged (never silently swallowed) and treated as a
    # non-match rather than allowed to break the whole search.
    try:
        if needle in todo.title.casefold():
            return True
        if todo.description and needle in todo.description.casefold():
            return True
        return any(needle in tag.casefold() for tag in todo.tags)
    except AttributeError:
        logger.warning("Skipping todo %s during search: unexpected field type", todo.id)
        return False


__all__ = ["TodoStore"]
