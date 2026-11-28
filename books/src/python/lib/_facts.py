#!/usr/bin/env python3
"""The identity facts a page may quote without copying them by hand.

A version number written into the manuscript goes stale the moment the tree is
re-digested, and no gate can tell an old version from a deliberate historical one.
Markdown may therefore write `{{source_version}}` (or `{{book_version}}`,
`{{book_date}}`), and the renderer fills them: the manuscript holds the reference,
the artifacts hold the value. Both sides read the same three facts here.
"""

from __future__ import annotations

import re

from lib import _config, _source_state

TOKEN_RE = re.compile(r"\{\{([a-z_]+)\}\}")

FACTS = ("book_version", "book_date", "source_version")


def version_facts() -> dict[str, str]:
    """What the tokens resolve to, measured from the configuration and the digest."""
    return {
        "book_version": str(_config.VERSION or ""),
        "book_date": str(_config.book_updated() or ""),
        "source_version": _source_state.source_version(),
    }


def fill(text: str, facts: dict[str, str] | None = None) -> str:
    """Replace `{{fact}}` with its value; an unknown fact stays visible, not blank."""
    resolved = version_facts() if facts is None else facts
    return TOKEN_RE.sub(lambda match: resolved.get(match.group(1)) or match.group(0), text)


def remaining(text: str) -> list[str]:
    """Tokens left in `text` — a name nothing resolves, or a fill that never ran."""
    return sorted(set(TOKEN_RE.findall(text)))
