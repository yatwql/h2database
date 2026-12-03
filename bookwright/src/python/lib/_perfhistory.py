#!/usr/bin/env python3
"""The per-run timing history: one JSON line per run, newest last.

Both readers live above this module — the perf gate compares against it, the
interactive menu estimates from it — and `core` may only import `lib`, so the file
format and its location belong here rather than in either of them.
"""

from __future__ import annotations

import json
import os

from lib import _log

DEFAULT_NAME = "perf-history.jsonl"


def path() -> str:
    """Where the rolling window lives for the active book."""
    # the log directory, so a test run records its history in the throwaway book
    # rather than next to the real deliveries
    folder = _log.log_dir()
    return os.path.join(folder, DEFAULT_NAME) if folder else os.devnull


def record(mode: str, seconds: float, steps, ts: str = "", target: str | None = None) -> str:
    """Append one run to the rolling window; returns the file it went to.

    The one writer for this format. Both callers use it — the tier runner for gate
    steps, `make.py` for the delivery steps, so a `deliver` run is measured by the
    same log the perf gate reads instead of only by log lines a person greps.
    """
    line = json.dumps(
        {"ts": ts, "mode": mode, "seconds": round(float(seconds), 2), "steps": list(steps)},
        ensure_ascii=False,
    )
    target = target or path()
    try:
        folder = os.path.dirname(target)
        if folder:
            os.makedirs(folder, exist_ok=True)
        with open(target, "a", encoding="utf-8") as handle:
            handle.write(line + "\n")
    except OSError:  # pragma: no cover - a read-only checkout still runs
        return target
    return target


def history(window: int = 20, source: str | None = None) -> list[dict]:
    """The newest `window` runs; unreadable or malformed lines are skipped."""
    target = source or path()
    if not window or not os.path.isfile(target):
        return []
    runs: list[dict] = []
    try:
        with open(target, encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                try:
                    runs.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    except OSError:
        return []
    return runs[-window:]
