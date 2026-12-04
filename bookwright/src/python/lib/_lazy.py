#!/usr/bin/env python3
"""The one lazy `lib._config` binding: attribute access reads the book in force now.

A module-level `from lib import _config` keeps the book that was active at import
time, so a process that switches books (the test fixture, the TUI) goes on reading the
previous one. The binding is a singleton instance rather than a `config()` factory
because every call site is already spelled `_config.<name>`: the import alone swaps the
binding, no call site changes.
"""

from __future__ import annotations

import types


class LazyConfig:
    """Resolves `lib._config` on every attribute access, so a book switch is seen.

    Writes are forwarded too: `mock.patch.object(module._config, name, value)` patched the
    config module itself before this proxy existed, and a test that mocks a config value
    must keep patching the module rather than shadowing it here.
    """

    __slots__ = ()

    def __getattr__(self, name: str):
        return getattr(_current(), name)

    def __setattr__(self, name: str, value: object) -> None:
        setattr(_current(), name, value)

    def __delattr__(self, name: str) -> None:
        delattr(_current(), name)


def _current() -> types.ModuleType:
    """The `lib._config` module in force now, re-resolved on every call."""
    from lib import _config  # noqa: PLC0415 - resolved per access, that is the point

    return _config


config = LazyConfig()
