#!/usr/bin/env python3
"""The per-run timing history: one JSON line per run, newest last.

Both readers live above this module — the perf gate compares against it, the
interactive menu estimates from it — and `core` may only import `lib`, so the file
format and its location belong here rather than in either of them.
"""

from __future__ import annotations

import contextlib
import json
import os

from lib import _log

DEFAULT_NAME = "perf-history.jsonl"


def _load_averages() -> tuple[float, float, float]:
    """The host's load average, or zeros where the platform has no such reading."""
    with contextlib.suppress(OSError, AttributeError):
        return tuple(float(value) for value in os.getloadavg())  # type: ignore[return-value]
    return (0.0, 0.0, 0.0)


def other_builds(proc_root: str = "/proc") -> int | None:
    """How many *other* `make.py` processes this host is running; None when unreadable.

    A run that shares the machine with another build is not comparable to one that had
    it to itself, and that is invisible in a step's own timing. None rather than 0 says
    "could not tell" — a host without `/proc` does not have zero other builds.
    """
    try:
        entries = os.listdir(proc_root)
    except OSError:
        return None
    ours = os.getpid()
    count = 0
    for entry in entries:
        if not entry.isdigit() or int(entry) == ours:
            continue
        try:
            with open(os.path.join(proc_root, entry, "cmdline"), "rb") as handle:
                command = handle.read()
        except OSError:
            continue
        if b"make.py" in command:
            count += 1
    return count


def machine_context(load=None, cpus=None, builds=None, proc_root: str = "/proc") -> dict:
    """What the machine looked like when a run was measured.

    Step timings alone cannot say whether a slow build is slow code or a busy host: the
    same `to_pdf` has read 137s and 187s on this machine with nothing changed. The
    readings are passed in by the tests and taken from the host by a real run.
    """
    averages = _load_averages() if load is None else tuple(load)
    return {
        "load1": round(float(averages[0]), 2),
        "load5": round(float(averages[1]), 2),
        "cpus": int(os.cpu_count() or 1) if cpus is None else int(cpus),
        "other_builds": other_builds(proc_root) if builds is None else int(builds),
    }


def context_note(context: dict | None) -> str:
    """One sentence of machine state for a human reading a baseline note."""
    if not context:
        return ""
    builds = context.get("other_builds")
    sharing = "未知" if builds is None else str(builds)
    return (
        f"采集时机器：load {context.get('load1', 0)}/{context.get('load5', 0)}，"
        f"{context.get('cpus', 0)} 核，另有 {sharing} 个 make.py 在跑。"
    )


def path() -> str:
    """Where the rolling window lives for the active book."""
    # the log directory, so a test run records its history in the throwaway book
    # rather than next to the real deliveries
    folder = _log.log_dir()
    return os.path.join(folder, DEFAULT_NAME) if folder else os.devnull


def record(
    mode: str,
    seconds: float,
    steps,
    ts: str = "",
    target: str | None = None,
    context: dict | None = None,
) -> str:
    """Append one run to the rolling window; returns the file it went to.

    The one writer for this format. Both callers use it — the tier runner for gate
    steps, `make.py` for the delivery steps, so a `deliver` run is measured by the
    same log the perf gate reads instead of only by log lines a person greps.

    `context` is the machine state the timings were taken in, written on the same line
    so a later reader compares timings that know how loaded the host was.
    """
    payload: dict = {
        "ts": ts,
        "mode": mode,
        "seconds": round(float(seconds), 2),
        "steps": list(steps),
    }
    if context:
        payload["context"] = dict(context)
    line = json.dumps(payload, ensure_ascii=False)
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
