"""Runtime configuration, sourced exclusively from the environment.

No credential is ever hard-coded or committed to source control. API tokens are
read from the ``TODO_API_TOKENS`` environment variable (comma-separated). If the
variable is unset or empty the service is *fail-closed*: every state-changing
request is rejected because there is no valid credential to match.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field

from . import limits

logger = logging.getLogger("todo_service")

# Environment variable names (never the values) live here.
ENV_TOKENS = "TODO_API_TOKENS"
ENV_MAX_PAGE_SIZE = "TODO_MAX_PAGE_SIZE"
ENV_DEFAULT_PAGE_SIZE = "TODO_DEFAULT_PAGE_SIZE"
ENV_MAX_BODY_BYTES = "TODO_MAX_BODY_BYTES"


def _parse_tokens(raw: str | None) -> frozenset[str]:
    if not raw:
        return frozenset()
    return frozenset(tok.strip() for tok in raw.split(",") if tok.strip())


def _int_env(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        value = int(raw)
    except ValueError:
        logger.warning("Ignoring non-integer value for %s; using default %d", name, default)
        return default
    return value if value > 0 else default


@dataclass(frozen=True)
class Settings:
    """Immutable, environment-derived configuration.

    The defaults track the shared :mod:`todo_service.limits` module so pagination
    and body-size enforcement stay consistent across every layer.
    """

    tokens: frozenset[str] = field(default_factory=frozenset)
    default_page_size: int = limits.DEFAULT_PAGE_SIZE
    max_page_size: int = limits.MAX_PAGE_SIZE
    max_body_bytes: int = limits.MAX_BODY_BYTES

    @property
    def auth_configured(self) -> bool:
        """True when at least one API token is configured."""
        return len(self.tokens) > 0

    def is_valid_token(self, token: str | None) -> bool:
        """Constant-membership check for a presented bearer token."""
        if not token:
            return False
        return token in self.tokens


def load_settings() -> Settings:
    """Build :class:`Settings` from the current environment.

    Emits a *warning* (never the token value) when no credentials are configured,
    so operators notice a fail-closed deployment without leaking secrets.
    """
    tokens = _parse_tokens(os.environ.get(ENV_TOKENS))
    if not tokens:
        logger.warning(
            "No API tokens configured via %s; all write operations will be rejected "
            "with 401 until credentials are provided.",
            ENV_TOKENS,
        )

    return Settings(
        tokens=tokens,
        default_page_size=_int_env(ENV_DEFAULT_PAGE_SIZE, limits.DEFAULT_PAGE_SIZE),
        max_page_size=_int_env(ENV_MAX_PAGE_SIZE, limits.MAX_PAGE_SIZE),
        max_body_bytes=_int_env(ENV_MAX_BODY_BYTES, limits.MAX_BODY_BYTES),
    )


__all__ = ["Settings", "load_settings", "ENV_TOKENS"]
