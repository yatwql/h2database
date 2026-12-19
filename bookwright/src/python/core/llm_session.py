#!/usr/bin/env python3
"""Channel-facing facade over `lib._llm` session usage helpers.

The channel layer (`app/`) reports session token/cost on exit and in UI headers, but
the LLM boundary policy keeps `lib._llm` imports inside the domain layers. This thin
wrapper forwards the session helpers so channels keep the architecture edge
`app -> core -> lib`.
"""

from __future__ import annotations

from lib import _llm


def session_start() -> tuple[str, int]:
    return _llm.session_start()


def session_track() -> tuple[str, int] | None:
    return _llm.session_track()


def log_session_usage() -> str:
    return _llm.log_session_usage()


def session_compact() -> str:
    return _llm.session_compact()


def session_summary() -> str:
    return _llm.session_summary()


def session_totals() -> dict:
    return _llm.session_totals()
