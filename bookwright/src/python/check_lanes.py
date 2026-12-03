#!/usr/bin/env python3
"""Run one tier's lanes at the same time without mixing up their evidence.

`check_runner` decides what runs, which lane it is in and the order inside a lane; this
module owns only the concurrency: one thread per lane, one verdict per step, and one
lock around what the lanes share — the journal append and the console line that says
which step just finished.

The dependency runs one way, as with `check_record`: nothing here knows what a step is
or which tier asked for it.
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Iterable, Sequence

# Three lanes append to the same day's journal and print to the same console. A section
# that lands inside another step's output is unreadable, and the fix is one lock rather
# than a journal per lane — a reader opens one file to see what the run did.
# Re-entrant because a step's console line and its journal section are written by the
# same thread, one after the other, and neither may block the other.
APPEND_LOCK = threading.RLock()


def say(text: str) -> None:
    """Print one step's line, alone: a second lane may not cut into it."""
    with APPEND_LOCK:
        print(text)


def run_lanes(
    phases: Sequence[Sequence[Sequence[str]]],
    order: Sequence[str],
    execute: Callable[[str], dict],
) -> list[dict]:
    """Run each phase's lanes at the same time, one phase after another.

    Steps inside a lane keep their order, because a lane is what needs them in order
    (`tests` writes the report `order` reads). The lanes of one phase read nothing from
    each other, which is why they may start together, and the caller's step order is
    what the record keeps so it still reads like the tier.

    Phases are the ordering the caller does need: a step that writes `dist/` gets a
    phase of its own, so nothing runs beside it.

    A step that fails stops the run from starting anything new — a lane already in
    flight finishes the step it is on, so the failure is reported by the step that hit
    it rather than by whatever ran beside it. An exception from a step would be lost
    inside a thread, so it is carried out and raised here, where a sequential run would
    have raised it.
    """
    stop = threading.Event()
    failures: list[BaseException] = []
    done: dict[str, dict] = {}

    def step_once(step: str) -> None:
        try:
            result = execute(step)
        except BaseException as exc:
            failures.append(exc)
            stop.set()
            return
        done[step] = result
        if result.get("code") != 0:
            stop.set()

    def lane(steps: Iterable[str]) -> None:
        for step in steps:
            if stop.is_set():
                return
            step_once(step)

    for phase in phases:
        threads = [
            threading.Thread(target=lane, args=(steps,), name=f"lane-{index}", daemon=True)
            for index, steps in enumerate(phase)
            if steps
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        if failures:
            raise failures[0]
        if stop.is_set():
            break
    return [done[step] for step in order if step in done]
