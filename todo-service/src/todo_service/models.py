"""Pydantic models describing the ToDo resource and its request/response shapes.

All length and collection bounds are re-exported from :mod:`todo_service.limits`
so the schema, the routes, and the settings agree on a single set of numbers.
Unknown fields are rejected (``extra="forbid"``) to prevent mass-assignment, and
server-generated fields (``id``, ``created_at``) are never accepted from clients.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .limits import (
    DESCRIPTION_MAX_LENGTH,
    MAX_TAGS,
    TAG_MAX_LENGTH,
    TITLE_MAX_LENGTH,
)

# Re-export the shared limits so callers can reference models.TITLE_MAX_LENGTH.
__all__ = [
    "TITLE_MAX_LENGTH",
    "DESCRIPTION_MAX_LENGTH",
    "TAG_MAX_LENGTH",
    "MAX_TAGS",
    "TodoCreate",
    "Todo",
    "TodoList",
]


def _validate_tags(tags: list[str] | None) -> list[str] | None:
    if tags is None:
        return None
    if len(tags) > MAX_TAGS:
        raise ValueError(f"at most {MAX_TAGS} tags are allowed")
    cleaned: list[str] = []
    for tag in tags:
        if not isinstance(tag, str):
            raise ValueError("each tag must be a string")
        stripped = tag.strip()
        if not stripped:
            raise ValueError("tags must be non-empty")
        if len(stripped) > TAG_MAX_LENGTH:
            raise ValueError(f"each tag must be at most {TAG_MAX_LENGTH} characters")
        cleaned.append(stripped)
    return cleaned


class TodoCreate(BaseModel):
    """Client-supplied payload for creating a ToDo.

    Only client-writable fields are accepted. Supplying ``id`` or ``created_at``
    (or any other unknown key) fails validation, so those server-generated fields
    can never be spoofed.
    """

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)

    title: Annotated[str, Field(min_length=1, max_length=TITLE_MAX_LENGTH)]
    description: Annotated[str | None, Field(default=None, max_length=DESCRIPTION_MAX_LENGTH)]
    completed: bool = False
    tags: list[str] | None = None

    @field_validator("title")
    @classmethod
    def _title_non_empty(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("title must not be empty or whitespace only")
        if len(stripped) > TITLE_MAX_LENGTH:
            raise ValueError(f"title must be at most {TITLE_MAX_LENGTH} characters")
        return stripped

    @field_validator("description")
    @classmethod
    def _description_bounds(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if len(value) > DESCRIPTION_MAX_LENGTH:
            raise ValueError(f"description must be at most {DESCRIPTION_MAX_LENGTH} characters")
        return value

    @field_validator("tags")
    @classmethod
    def _tags_bounds(cls, value: list[str] | None) -> list[str] | None:
        return _validate_tags(value)


class Todo(BaseModel):
    """The full server-side ToDo resource returned to clients."""

    model_config = ConfigDict(extra="forbid")

    id: str
    title: str
    description: str | None = None
    completed: bool = False
    tags: list[str] = Field(default_factory=list)
    created_at: datetime


class TodoList(BaseModel):
    """A paginated page of ToDo items."""

    model_config = ConfigDict(extra="forbid")

    items: list[Todo]
    total: int
    limit: int
    offset: int
