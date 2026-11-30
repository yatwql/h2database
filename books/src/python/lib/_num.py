#!/usr/bin/env python3
"""Coercions with a documented default.

Gates and reports read numbers from three places that are not typed: configuration
files a person edits, JSON baselines written by earlier runs, and regular expressions
that already guarantee digits. A mistyped knob must not turn a report into a traceback,
and the default it falls back to belongs next to the coercion rather than in every
caller.
"""

from __future__ import annotations


def as_int(value: object, default: int = 0) -> int:
    """`value` as an int, or `default` when it is absent or not a number."""
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default


def as_float(value: object, default: float = 0.0) -> float:
    """`value` as a float, or `default` when it is absent or not a number."""
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default
