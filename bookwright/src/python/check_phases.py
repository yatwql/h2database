#!/usr/bin/env python3
"""The tier phase tables: lanes that run at the same time, phases that run in order.

`check_runner` decides what a tier runs; this module says which steps may overlap. A
lane is an ordered group of steps; the lanes of one phase run together. Everything not
named here runs in a step order the caller gave.
"""

from __future__ import annotations

COVERAGE_STEP = "cover-changed"

PHASES = {
    "p1": (
        (("build",),),
        # read-only gates and the measured suite touch nothing in common: `tests` snapshots
        # `dist/` and `logs/`, the gates only read them
        (("lint", "gates"), ("artifact-gates",), ("tests", COVERAGE_STEP)),
    ),
    "mixed": (
        (
            ("lint-changed", "lint", "fast-gates", "gates-changed"),
            ("tests", COVERAGE_STEP),
        ),
    ),
    "p2": (
        (("build",),),
        (("deliver",), ("lint", "gates")),
        (("tests",), ("order",), ("slow",), ("artifact-gates",)),
        # coverage runs the whole suite under measurement: it gets its own phase and
        # lane, so no other pytest session snapshots `dist/` beside it
        (("cover",),),
    )
}


def phases_for(key: str, steps: tuple[str, ...]) -> tuple[tuple[tuple[str, ...], ...], ...]:
    """The tier's phases with the steps this run kept, empty lanes and phases dropped.

    A tier with no phase table is one phase of one lane in the tier's own order, which
    keeps the table a statement about `p2` rather than a new way every tier runs. A step
    the table does not place still runs, in a phase of its own at the end.
    """
    table = PHASES.get(key)
    if not table:
        return ((steps,),) if steps else ()
    phases = []
    for phase in table:
        lanes = tuple(tuple(step for step in lane if step in steps) for lane in phase)
        lanes = tuple(lane for lane in lanes if lane)
        if lanes:
            phases.append(lanes)
    placed = {step for phase in table for lane in phase for step in lane}
    stray = tuple(step for step in steps if step not in placed)
    if stray:
        phases.append((stray,))
    return tuple(phases)


