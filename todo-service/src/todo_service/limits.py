"""Single source of truth for input-size and pagination limits.

Every layer (pydantic models, request routes, and settings defaults) imports the
bounds from this module so a limit is defined exactly once. Changing a value here
changes it everywhere, which keeps documentation, validation, and enforcement in
lock-step (see the security requirement "Enforce size and length limits").
"""

from __future__ import annotations

# --- String / collection field limits -------------------------------------
TITLE_MAX_LENGTH: int = 200
DESCRIPTION_MAX_LENGTH: int = 2_000
TAG_MAX_LENGTH: int = 50
MAX_TAGS: int = 20
SEARCH_QUERY_MAX_LENGTH: int = 200

# Maximum accepted length of a ToDo id in a path parameter. Server-generated ids
# are 32-char uuid4 hex strings; the bound bounds the work done validating a path.
TODO_ID_MAX_LENGTH: int = 64

# --- Whole-request limit ----------------------------------------------------
# Maximum accepted request body size, in bytes. Anything larger is rejected
# before the body is parsed.
MAX_BODY_BYTES: int = 64 * 1024  # 64 KiB

# --- Pagination -------------------------------------------------------------
DEFAULT_PAGE_SIZE: int = 20
MAX_PAGE_SIZE: int = 100

__all__ = [
    "TITLE_MAX_LENGTH",
    "DESCRIPTION_MAX_LENGTH",
    "TAG_MAX_LENGTH",
    "MAX_TAGS",
    "SEARCH_QUERY_MAX_LENGTH",
    "TODO_ID_MAX_LENGTH",
    "MAX_BODY_BYTES",
    "DEFAULT_PAGE_SIZE",
    "MAX_PAGE_SIZE",
]
