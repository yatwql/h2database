#!/usr/bin/env python3
"""The book's term aliases: `中文 -> English`, from `data/book/glossary.toml [aliases]`.

Two sides read this table and must not disagree: the draft side writes `中文（English）` into
a generated chapter, and the judge side (`audit/editorial.py`) counts the pairs it may see in
the prose. One reader, so a book that renames a term cannot be judged against the old name.
"""

from __future__ import annotations

import tomllib

_CACHE: dict[str, dict[str, str]] = {}


def aliases(path: str) -> dict[str, str]:
    """The alias table at `path`, read once per run; an unreadable file means no aliases.

    The caller resolves the path from its own config, so a test that points a command at a
    temporary book gets that book's terms rather than the ones this process started with.
    """
    cached = _CACHE.get(path)
    if cached is not None:
        return cached
    try:
        with open(path, "rb") as fh:
            data = tomllib.load(fh)
    except (OSError, tomllib.TOMLDecodeError):
        _CACHE[path] = {}
        return {}
    table = {str(key): str(value) for key, value in (data.get("aliases") or {}).items()}
    _CACHE[path] = table
    return table
