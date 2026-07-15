"""Static code-quality contract tests.

These guard the code-quality remediations from the jury reports so they cannot
silently regress: the exported ASGI middleware must keep complete type hints on
its public methods, and the CLI must not reintroduce the unused ``os`` import.
"""

from __future__ import annotations

import inspect
import typing

from todo_service.app import BodySizeLimitMiddleware


def _assert_fully_annotated(func) -> None:
    sig = inspect.signature(func)
    hints = typing.get_type_hints(func)
    for name, param in sig.parameters.items():
        if name == "self":
            continue
        assert name in hints, f"parameter '{name}' of {func.__qualname__} is not annotated"
    assert "return" in hints, f"{func.__qualname__} is missing a return annotation"


def test_body_size_middleware_methods_are_type_annotated() -> None:
    # The middleware is exported in __all__; its public ASGI methods must carry
    # complete parameter and return annotations (jury remediation).
    _assert_fully_annotated(BodySizeLimitMiddleware.__init__)
    _assert_fully_annotated(BodySizeLimitMiddleware.__call__)
    _assert_fully_annotated(BodySizeLimitMiddleware._reject)


def test_cli_module_has_no_unused_os_import() -> None:
    from cli import main as cli_main

    # The unused ``import os`` was removed; ensure it is not silently reintroduced.
    assert not hasattr(cli_main, "os")
